#!/usr/bin/python3
"""Serve the daily edition and item conversations on the Mac's loopback interface."""
from datetime import datetime
from html import escape
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlsplit
import fcntl
import hmac
import json
import os
import re
import secrets
import subprocess
import sys
import threading

from edition import chat, deepseek
from edition.desk_sources import CST, TOPICS

ROOT=Path(__file__).resolve().parent.parent
STATE=ROOT/'state/trendradar'
PAGE=STATE/'output/reading/daily.html'
EDITION=Path(__file__).with_name('edition')
MEDIA=PAGE.parent/'media'
PORT=18742
ORIGIN='http://127.0.0.1:'+str(PORT)
TOKEN=secrets.token_urlsafe(32)
LOCK=threading.Lock()
CHAT_SLOTS=threading.BoundedSemaphore(3)
SETTINGS_LOCK=threading.Lock()
PROBE_SLOT=threading.Lock()
child=None


def busy():
    if child is not None and child.poll() is None:return True
    with (STATE/'run.lock').open('a') as handle:
        try:fcntl.flock(handle,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:return True
    return False


def reading_page(page):
    # Bind the buttons to the exact issue the browser receives, including editions created before chat support.
    assets=(f'<meta name="chat-edition" content="{chat.edition_key(page)}">'
            '<link rel="stylesheet" href="/chat.css"><script src="/chat.js" defer></script>'
            '<link rel="stylesheet" href="/api-settings.css"><script src="/api-settings.js" defer></script>')
    page=page.replace('</head>',assets+'</head>',1)
    return page.replace(MEDIA.as_uri()+'/','/media/')


def empty_reader():
    now=datetime.now(CST)
    empty_tabs=''.join(f'<button class="tab" data-filter="{escape(topic)}" aria-pressed="false">{escape(topic)}</button>'
                       for topic in TOPICS)
    template=(EDITION/'edition.html').read_text()
    values={'DAY':now.date().isoformat(),'DATE':now.strftime('%Y年%m月%d日'),'WEEK':'首次设置',
            'TIME':'尚未','TOTAL':'0','STORIES':'','TABS':empty_tabs,'GROUPS':'','STATUS':'','MODEL':'待配置'}
    page=re.sub(r'@@([A-Z]+)@@',lambda match:values[match[1]],template)
    return page.replace('本期没有符合条件的条目。','请先在右上角打开「API 接入」，保存配置后点「立即刷新」。')


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):pass

    def respond(self,status,mime,data):
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)))
        self.send_header('Cache-Control','no-store' if not mime.startswith('image/') else 'private, max-age=86400')
        self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'")
        self.end_headers();self.wfile.write(data)

    def json_response(self,status,payload):
        self.respond(status,'application/json; charset=utf-8',json.dumps(payload,ensure_ascii=False).encode())

    def allowed(self):
        return self.headers.get('Host')==ORIGIN.split('//')[1]

    def do_GET(self):
        if not self.allowed():return self.respond(403,'text/plain',b'')
        path=urlsplit(self.path).path
        if path=='/status':
            log=STATE/'last-run.log'
            try:tail=log.read_bytes()[-1800:].decode(errors='ignore')
            except OSError:tail=''
            stat=PAGE.stat() if PAGE.exists() else None
            data=dict(application='orbitbrief',token=TOKEN,busy=busy(),version=str(stat.st_mtime_ns) if stat else '',failed='保留上一期' in tail)
            return self.respond(200,'application/json',json.dumps(data).encode())
        if path=='/':
            try:
                page=reading_page(PAGE.read_text())
                return self.respond(200,'text/html; charset=utf-8',page.encode())
            except FileNotFoundError:return self.respond(200,'text/html; charset=utf-8',reading_page(empty_reader()).encode())
        if path in ('/chat.js','/chat.css','/api-settings.js','/api-settings.css'):
            asset=EDITION/path[1:]
            mime='application/javascript' if asset.suffix=='.js' else 'text/css'
            return self.respond(200,mime+'; charset=utf-8',asset.read_bytes())
        match=re.fullmatch(r'/media/([A-Za-z0-9_-]{1,68}\.jpg)',path)
        if match:
            try:return self.respond(200,'image/jpeg',(MEDIA/match[1]).read_bytes())
            except FileNotFoundError:pass
        self.respond(404,'text/plain',b'')

    def do_POST(self):
        global child
        if not (self.allowed() and self.headers.get('Origin')==ORIGIN and
                hmac.compare_digest(self.headers.get('X-Reader-Token','').encode(),TOKEN.encode())):
            return self.respond(403,'text/plain',b'')
        if self.path=='/chat':
            return self.chat_request()
        if self.path=='/api-settings':
            return self.settings_request()
        if self.path!='/refresh':
            return self.respond(404,'text/plain',b'')
        if not deepseek.public_settings(STATE)['has_key']:
            return self.json_response(412,{'error':'请先通过「API 接入」保存模型配置。'})
        with LOCK:
            if not busy():child=subprocess.Popen([sys.executable,ROOT/'bin/news.py'],stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.respond(202,'application/json',b'{"accepted":true}')

    def request_body(self, limit):
        size=int(self.headers.get('Content-Length',''))
        if not 0<size<=limit:raise ValueError()
        self.connection.settimeout(8)
        return self.rfile.read(size)

    def settings_request(self):
        try:
            values=json.loads(self.request_body(12_000))
            if not isinstance(values,dict):raise ValueError()
            action=values.get('action')
            with SETTINGS_LOCK:
                if action=='view':
                    return self.json_response(200,deepseek.public_settings(STATE))
                if action=='reset':
                    deepseek.settings_path(STATE).unlink(missing_ok=True)
                    return self.json_response(200,deepseek.public_settings(STATE))
                if action not in ('save','test'):
                    raise ValueError()
                profile=deepseek.proposed_profile(STATE,values)
                if action=='save':
                    deepseek.save_profile(STATE,profile)
                    return self.json_response(200,deepseek.public_settings(STATE))
        except deepseek.SettingsError as error:
            return self.json_response(400,{'error':str(error)})
        except (ValueError,UnicodeError,TimeoutError):
            return self.json_response(400,{'error':'请检查接口设置后重试。'})
        except OSError:
            return self.json_response(503,{'error':'暂时无法写入本机设置。'})

        if not PROBE_SLOT.acquire(blocking=False):
            return self.json_response(429,{'error':'正在测试另一条连接，请稍候。'})
        try:
            if not deepseek.probe(profile):
                return self.json_response(422,{'error':'接口已响应，请检查模型是否支持 JSON 输出。'})
        except HTTPError as error:
            if error.code in (401,403):
                return self.json_response(422,{'error':'接口拒绝了认证，请检查密钥及模型权限。'})
            return self.json_response(422,{'error':f'接口返回 HTTP {error.code}，请检查地址与模型。'})
        except (OSError,ValueError,KeyError,IndexError,TypeError,AttributeError):
            return self.json_response(422,{'error':'测试未通过，请检查地址、模型与 JSON 输出支持。'})
        finally:
            PROBE_SLOT.release()
        return self.json_response(200,{'ok':True})

    def chat_request(self):
        try:
            version,index,turns=chat.decode_chat(self.request_body(32_000))
        except (ValueError,UnicodeError,TimeoutError):
            return self.json_response(400,{'error':'问题格式不正确，请重新输入。'})

        try:
            page=PAGE.read_text()
        except OSError:
            return self.json_response(503,{'error':'暂时无法读取这期日报。'})
        if not hmac.compare_digest(chat.edition_key(page),version):
            return self.json_response(409,{'error':'日报已更新。关闭对话后可在新版打开该条目。'})
        story=chat.story_context(page,index)
        if story is None:
            return self.json_response(404,{'error':'在这期日报里找不到该条目。'})
        if not CHAT_SLOTS.acquire(blocking=False):
            return self.json_response(503,{'error':'已有多个对话请求在处理，请稍后重试。'})
        try:
            answer=chat.ask(story,turns,STATE)
        except RuntimeError:
            return self.json_response(503,{'error':'本机模型 API 配置暂时不可用。'})
        except (OSError,ValueError,KeyError,TypeError,IndexError,AttributeError):
            return self.json_response(502,{'error':'模型 API 暂时没有返回有效回复，请稍后重试。'})
        finally:
            CHAT_SLOTS.release()
        self.json_response(200,{'answer':answer})


if __name__=='__main__':
    os.umask(0o077)
    ThreadingHTTPServer(('127.0.0.1',PORT),Handler).serve_forever()
