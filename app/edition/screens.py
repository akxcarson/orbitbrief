"""Capture public source images in a temporary browser profile without user credentials."""
import asyncio
import base64
from html import escape
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from urllib.request import urlopen,Request
import websockets

BROWSERS=('Google Chrome','Chromium','Microsoft Edge','Brave Browser')


def browser_path():
    for directory in (Path('/Applications'), Path.home()/'Applications'):
        for browser in BROWSERS:
            executable=directory/(browser+'.app')/'Contents/MacOS'/browser
            if executable.is_file():
                return str(executable)
    return None


class Tab:
    def __init__(self,ws):
        self.ws=ws
        self.seq=0

    async def call(self,method,params=None,timeout=6):
        self.seq+=1
        ident=self.seq
        await self.ws.send(json.dumps(dict(id=ident,method=method,params=params or {})))
        deadline=asyncio.get_running_loop().time()+timeout
        while True:
            msg=json.loads(await asyncio.wait_for(self.ws.recv(),max(0.05,deadline-asyncio.get_running_loop().time())))
            if msg.get('id')==ident:
                if 'error' in msg:raise ValueError()
                return msg.get('result',{})

    async def js(self,expr):
        result=await self.call('Runtime.evaluate',dict(expression=expr,returnByValue=True))
        return result.get('result',{}).get('value')

    async def shot(self,path,minimum=12000):
        shot=await self.call('Page.captureScreenshot',dict(format='jpeg',quality=79,captureBeyondViewport=False))
        data=base64.b64decode(shot['data'])
        if len(data)<minimum:return False
        dst=Path(path)
        temp=dst.with_suffix('.partial')
        temp.write_bytes(data)
        temp.replace(dst)
        return True


MATCH=r"""(()=>{
const normalize=s=>s.toLowerCase().replace(/[\s\p{P}\p{S}]/gu,'');
const wanted=normalize(EXPECTED);
function shingles(s){return new Set(Array.from({length:Math.max(0,s.length-1)},(_,i)=>s.slice(i,i+2)))}
const tokens=shingles(wanted);
function strength(x){if(x.includes(wanted))return 1;const a=shingles(x);return [...tokens].filter(t=>a.has(t)).length/Math.max(tokens.size,1)}
let heading=null,best=0;
for(const el of document.querySelectorAll('h1,h2,h3,h4,[role="heading"],header strong,b,span,p,td,div')){
 const s=el.innerText?.trim();if(!s||s.length>225||el.children.length>5)continue;
 const rect=el.getBoundingClientRect();if(rect.width<35||rect.height<8||rect.height>250)continue;
 const n=strength(normalize(s));
 if(n>best){heading=el;best=n}
}
if(!heading||best<.55)return false;
const rect=heading.getBoundingClientRect();
if(rect.top>360||rect.top<40)window.scrollTo(0,Math.max(0,window.scrollY+rect.top-105));
return true})()"""

STYLE="""<style>
*{box-sizing:border-box}body{margin:0;padding:50px 68px;background:#eeeae1;color:#253532;font-family:PingFang SC,Helvetica,Arial,sans-serif}
main{min-height:420px;border-left:8px solid #216155;border-top:1px solid #c2c8bb;padding:35px 42px;background:#fdfaf3}
header{font-size:20px;font-weight:650;color:#266154;line-height:1.4}h1{font-size:44px;font-family:Songti SC,PingFang SC,serif;margin:22px 0;line-height:1.35}
p{font-size:22px;line-height:1.55;margin:0 0 24px;max-width:890px}.domain{font-size:17px;color:#51665c}
</style>"""


async def fallback(tab,item):
    frame=(await tab.call('Page.getFrameTree'))['frameTree']['frame']['id']
    dest=item['cover']
    section='岗位资料卡' if item['category']=='对口就业' else '来源资料卡'
    h=escape(item['headline'][:105])
    details=escape(item['description'][:110])
    source=escape(item['source'])
    host=escape(urlsplit(item['url']).hostname or '')
    document='<meta charset="utf-8">'+STYLE+f'<main><header>{section} · {source}</header><h1>{h}</h1><p>{details}</p><div class="domain">{host}</div></main>'
    await tab.call('Page.setDocumentContent',dict(frameId=frame,html=document))
    await tab.shot(dest,2000)


async def source(tab,item):
    nav=await tab.call('Page.navigate',{'url':item['url']},timeout=6)
    if nav.get('errorText'):return False
    expr=MATCH.replace('EXPECTED',json.dumps(item['title'],ensure_ascii=False))
    for _ in range(8):
        await asyncio.sleep(.5)
        if await tab.js(expr):
            await asyncio.sleep(.15)
            return await tab.shot(item['dest'])
    return False


async def worker(wsurl,items):
    async with websockets.connect(wsurl,max_size=16_000_000,open_timeout=6) as ws:
        tab=Tab(ws)
        await tab.call('Page.enable')
        await tab.call('Emulation.setDeviceMetricsOverride',dict(width=1120,height=620,deviceScaleFactor=1,mobile=False))
        for item in items:
            try:
                if await source(tab,item):continue
            except (OSError,TimeoutError,asyncio.TimeoutError,ValueError):pass


async def run(items):
    browser=browser_path()
    if not items or not browser:return
    with tempfile.TemporaryDirectory() as profile:
        proc=subprocess.Popen([browser,'--headless','--disable-gpu','--disable-extensions','--disable-background-networking','--no-first-run','--disable-sync','--remote-debugging-port=0','--user-data-dir='+profile,'about:blank'],stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            portfile=Path(profile)/'DevToolsActivePort'
            for _ in range(100):
                if portfile.exists():break
                await asyncio.sleep(.12)
            port=portfile.read_text().splitlines()[0]
            base='http://127.0.0.1:'+port
            def new_tab():
                req=Request(base+'/json/new?about:blank',method='PUT')
                with urlopen(req,timeout=5) as response:
                    return json.load(response)['webSocketDebuggerUrl']
            tabs=[new_tab() for _ in range(min(6,len(items)))]
            await asyncio.gather(*(worker(t,items[i::len(tabs)]) for i,t in enumerate(tabs)),return_exceptions=True)
            missing=[item for item in items if not Path(item['dest']).exists() and not Path(item['cover']).exists()]
            if missing:
                async with websockets.connect(new_tab(),max_size=16_000_000,open_timeout=6) as ws:
                    tab=Tab(ws)
                    await tab.call('Page.enable')
                    await tab.call('Emulation.setDeviceMetricsOverride',dict(width=1120,height=620,deviceScaleFactor=1,mobile=False))
                    for item in missing:
                        try:await fallback(tab,item)
                        except (OSError,TimeoutError,asyncio.TimeoutError,ValueError,KeyError):continue
        finally:
            proc.terminate()
            try:proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()
                proc.wait()


if __name__=='__main__':asyncio.run(run(json.load(sys.stdin)))
