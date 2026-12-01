"""Collect a short public source excerpt and a local, attributed illustration per article."""
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qsl, urlencode, urljoin, urlsplit, urlunsplit
from urllib.request import Request, HTTPRedirectHandler, build_opener
import hashlib
import ipaddress
import re
import socket
import subprocess
import tempfile

from desk_sources import JOBS, plain

ASSETS=Path(__file__).resolve().parent
UA='Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 Chrome/140.0.0.0 Safari/537.36'
BAD_IMAGE=re.compile(r'logo|placeholder|default[-_.]|avatar|favicon|share[-_]?card|share[-_]?pic|icon[-_.]|qr[-_]?code|wechat|weixin|og[-_]default',re.I)


def public_url(url):
    p=urlsplit(url)
    if p.scheme not in ('http','https') or not p.hostname or p.username or p.password or p.port not in (None,80,443):raise ValueError('url')
    addresses=socket.getaddrinfo(p.hostname,p.port or (443 if p.scheme=='https' else 80),type=socket.SOCK_STREAM)
    # Some macOS network clients use the benchmarking range for a known public hostname.
    known=('chinanews.com.cn','chinanews.com','cns.com.cn','chinawriter.com.cn','eccn.com','bbc.com','bbci.co.uk','un.org','unmultimedia.org','mit.edu','openai.com','ctfassets.net','oaistatic.com','google','google.com','googleusercontent.com','gstatic.com','deepmind.com','federalreserve.gov','europa.eu','thepaper.cn','cls.cn','clsimg.com','stats.gov.cn','arxiv.org','wikimedia.org','wikipedia.org','deepmind.google','apple.com','shlab.org.cn','baidu.com','bcebos.com','zhiye.com','scnu.edu.cn','81.cn','msa.gov.cn','bysjy.com.cn')
    managed=any(p.hostname==d or p.hostname.endswith('.'+d) for d in known)
    overlay=ipaddress.ip_network('198.18.0.0/15')
    for entry in addresses:
        address=ipaddress.ip_address(entry[4][0])
        if not address.is_global and not (managed and address.version==4 and address in overlay):raise ValueError('address')
    if not addresses:raise ValueError('address')
    return url


class Redirect(HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        return super().redirect_request(req,fp,code,msg,headers,public_url(newurl))


def read(url,limit):
    req=Request(public_url(url),headers={'User-Agent':UA,'Accept':'*/*'})
    with build_opener(Redirect()).open(req,timeout=6) as response:
        return response.read(limit+1),response.geturl(),response.headers


class Extract(HTMLParser):
    def __init__(self):
        super().__init__();self.meta={};self.parts=[];self.line=None;self.inline=[];self.paper=[];self.ignored=0;self.in_title=False;self.title=[]

    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag in ('script','style','noscript'):self.ignored+=1
        if self.ignored:return
        if tag=='meta':
            key=(a.get('property') or a.get('name') or '').lower()
            if key and a.get('content'):self.meta.setdefault(key,a['content'])
        if tag=='title':self.in_title=True
        if tag=='p':self.line=[]
        if tag=='img' and a.get('src'):
            alt=a.get('alt') or a.get('title') or ''
            if 'ltx_graphics' in (a.get('class') or ''):self.paper.append((a['src'],'论文图 '+alt[:100]))
            if self.line is not None or len(alt)>18:self.inline.append((a['src'],alt or '正文插图'))

    def handle_endtag(self,tag):
        if tag in ('script','style','noscript'):self.ignored=max(0,self.ignored-1)
        if tag=='title':self.in_title=False
        if tag=='p' and self.line is not None:
            value=' '.join(''.join(self.line).split())
            if 28<=len(value) and not re.search('cookie|订阅|举报|免责声明|ICP备|版权归|copyright|责任编辑|客户端|advertisement|点击.*分享|sign up|隐私政策',value,re.I):self.parts.append(value)
            self.line=None

    def handle_data(self,s):
        if self.in_title:self.title.append(s)
        if self.line is not None and not self.ignored:self.line.append(s)


def local_image(url,folder):
    p=urlsplit(url)
    if p.hostname=='images.ctfassets.net':
        options=dict(parse_qsl(p.query))
        options.update(w='840',fm='jpg',q='76')
        options.pop('h',None)
        url=urlunsplit(p._replace(query=urlencode(options)))
    dest=folder/(hashlib.sha256(url.encode()).hexdigest()+'.jpg')
    if dest.exists():return dest
    data,_,_=read(url,5_000_000)
    if len(data)>5_000_000 or not (data.startswith((b'\xff\xd8',b'\x89PNG')) or (data[:4]==b'RIFF' and data[8:12]==b'WEBP')):return None
    with tempfile.TemporaryDirectory(dir=folder) as d:
        src=Path(d)/'source';tmp=Path(d)/'out.jpg';src.write_bytes(data)
        r=subprocess.run(['/usr/bin/sips','-g','pixelWidth','-g','pixelHeight',str(src)],capture_output=True,timeout=8,text=True)
        dims=re.findall(r'pixel(?:Width|Height):\s*(\d+)',r.stdout)
        if len(dims)!=2:return None
        w,h=map(int,dims)
        if min(w,h)<140 or max(w,h)>12000 or w/h>4 or w/h<0.6:return None
        r=subprocess.run(['/usr/bin/sips','-s','format','jpeg','-s','formatOptions','76','-Z','850',str(src),'--out',str(tmp)],capture_output=True,timeout=12)
        if r.returncode or not tmp.is_file():return None
        tmp.replace(dest)
    return dest


def enrich(items,state):
    folder=state/'output/reading/media';folder.mkdir(parents=True,exist_ok=True)
    def one(a):
        topic=a['topic'];title=a['title'];paper=a['src'].startswith('arXiv')
        a['options']=[];a['evidence']=a['summary'][:1600];a['excerpt']=''
        target=a['url'].replace('/abs/','/html/') if paper else a['url']
        if urlsplit(target).hostname=='openai.com' and '/index/' in target:target=target.rstrip('/')+'/'
        if 'news.google.com' in target:return
        try:
            data,base,headers=read(target,1_500_000)
            charset=headers.get_content_charset() or ('gb18030' if re.search(br'charset=["\s]*(gb2312|gbk|gb18030)',data[:12000],re.I) else 'utf-8')
            parser=Extract();parser.feed(data.decode(charset,errors='replace'))
            meta=parser.meta
            parts=[a['summary'],meta.get('og:description') or meta.get('description','')]
            # Extract paragraphs only from a page whose own headline matches the requested article.
            page_title=meta.get('og:title') or ''.join(parser.title)
            tokens=lambda s:set(re.findall(r'[\u3400-\u9fff]|[a-z0-9]{2,}',s.lower()))
            orig=tokens(title);page=tokens(page_title)
            matched=bool(orig and len(orig&page)/len(orig)>=.56)
            if matched:
                parts+=parser.parts[:5]
                a['excerpt']=next((plain(text) for text in parser.parts if len(text)>55), '')
            if not matched and not paper:return
            if not paper and topic!=JOBS:a['evidence']=' '.join(dict.fromkeys(plain(x) for x in parts if x))[:2300]
            desc=meta.get('og:image:alt') or meta.get('twitter:image:alt') or ''
            candidates=parser.paper[:3] if paper else [(meta.get(k,''),desc or '原文分享配图') for k in ('og:image','twitter:image','twitter:image:src')]+parser.inline[:8]
            used=set()
            for candidate,label in candidates:
                if not candidate or BAD_IMAGE.search(candidate):continue
                url=urljoin(base,candidate)
                if url in used:continue
                used.add(url)
                try:img=local_image(url,folder)
                except (OSError,ValueError,subprocess.SubprocessError):continue
                if img:
                    a['options'].append(dict(file=img.as_uri(),caption='论文原图' if paper else '原文配图',url=target,author=a['src'],license='',label=label))
                    if len(a['options'])==2:break
        except (OSError,ValueError,LookupError,subprocess.SubprocessError):return
    with ThreadPoolExecutor(max_workers=9) as pool:list(pool.map(one,items))
