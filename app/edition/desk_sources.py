from datetime import datetime, timezone, timedelta
from html import unescape
import json
import os
from pathlib import Path
import re
import sqlite3
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

CST=timezone(timedelta(hours=8))
TOPICS=['AI 要闻','对口就业','3DGS 与三维视觉','船舶技术','视觉与航海','国内时政民生','国内经济','国际政情民生','国际经济','国际重大事件']
AI,JOBS,VISION,SHIP,CROSS,HOME,ECON,WORLD,GLOBAL,EVENT=TOPICS
FEEDS={
 'ai-openai':(AI,'OpenAI','企业发布',10,'openai.com'),
 'ai-deepmind':(AI,'Google DeepMind','研究机构发布',14,'deepmind.google'),
 'ai-mit':(AI,'MIT News','高校报道',10,'mit.edu'),
 'cn-china':(HOME,'中国新闻网','通讯社报道',3,'chinanews.com.cn'),
 'cn-society':(HOME,'中国新闻网','通讯社报道',3,'chinanews.com.cn'),
 'cn-finance':(ECON,'中国新闻网','通讯社报道',3,'chinanews.com.cn'),
 'cn-world':(WORLD,'中国新闻网','通讯社报道',3,'chinanews.com.cn'),
 'bbc-zh':(WORLD,'BBC 中文','媒体报道',5,'bbc.com'),
 'un-zh':(WORLD,'联合国新闻','国际组织报道',5,'un.org'),
 'fed':(GLOBAL,'美联储','央行发布',10,'federalreserve.gov'),
 'ecb':(GLOBAL,'欧洲央行','央行发布',7,'ecb.europa.eu'),
 'vision-paper':(VISION,'arXiv cs.CV','预印本',14,'arxiv.org'),
 'sea-paper':(CROSS,'arXiv','预印本',60,'arxiv.org'),
 'ship-verified':(SHIP,'','媒体报道',14,'news.google.com'),
 'shipping':(SHIP,'','媒体报道',10,'news.google.com'),
 'engines':(SHIP,'','媒体报道',10,'news.google.com'),
 'offshore':(SHIP,'','媒体报道',10,'news.google.com'),
 'regulation':(SHIP,'','媒体报道',10,'news.google.com')}
SHIP_FEEDS={'ship-verified','shipping','engines','offshore','regulation'}
AI_WORD=r'人工智能|生成式|智能体|大模型|语言模型|世界模型|多模态|机器学习|英伟达|训练芯片|\bAI\b|DeepSeek|OpenAI|Gemini|Anthropic|Nvidia'
OVERSEAS=r'美联储|美国经济|欧元区|欧洲央行|全球经济|日元|美债|日本央行|國際貨幣|国际货币|世界银行|歐元區|通貨膨脹'
BIG=r'停火|选举|大选|總統|总统|地震|空袭|空襲|安理会|安理會|人道危机|难民|饥荒|国事访问|國事訪問|紧急状态|戰爭|战争|伤亡|峰会'
SHIPWORDS=r'船舶|船用|船厂|造船|船坞|首艘|轮机|海工|潜水器|海上平台|船型|海上风电|LNG船|海事|电船|海缆'
TECH=r'首艘|首制|首台|突破|交付|研制|建造|试航|认证|首创|推进|设计|燃料|海试|动力|自主航行|下水|加注|低碳|监测|监管|平台|敷设'
VISIBLE=re.compile(r'<[^>]*>|\s+')
def plain(s):
 return ' '.join(unescape(VISIBLE.sub(' ',s or '')).split())
def host_ok(url,domain):
 p=urlsplit(url)
 return p.scheme in ('http','https') and (p.hostname==domain or (p.hostname or '').endswith('.'+domain))
def article(topic,title,src,kind,url,stamp,summary='',detail=''):
 return dict(topic=topic,title=plain(title),src=src,kind=kind,url=url,date=stamp,summary=plain(summary),detail=detail)
def collect(state,date):
 path=state/'output/rss'/(date.date().isoformat()+'.db')
 rows=[]
 if not path.is_file():return rows
 with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as db:
  for fid,title,url,stamp,summary in db.execute('select feed_id,title,url,published_at,summary from rss_items order by published_at desc'):
   if fid not in FEEDS or not stamp:continue
   topic,src,kind,days,domain=FEEDS[fid]
   try:
    pub=datetime.fromisoformat(stamp.replace('Z','+00:00'))
    if pub.tzinfo is None:pub=pub.replace(tzinfo=timezone.utc)
    pub=pub.astimezone(CST)
   except ValueError:continue
   if not timedelta(hours=-1)<=date-pub<=timedelta(days=days):continue
   if not host_ok(url,domain):continue
   if fid.startswith('ai-') and any(p in url for p in ['/customer-stories/','/business/','/academy/']):continue
   if fid in SHIP_FEEDS:
    title,sep,src=title.rpartition(' - ')
    if not sep or not re.search('新华|中国新闻网|中新网|科技日报|中国船舶|中国船级社|中国科技网|中国交通新闻网|国际船舶网|交通运输部',src):continue
    if not re.search(SHIPWORDS,title,re.I) or not re.search(TECH,title):continue
    kind='机构发布' if '船级社' in src or '中国船舶集团' in src else '媒体报道'
    summary=''
   if fid=='sea-paper' and not re.search(r'reconstruction|visual SLAM|splatting|stereo|point cloud|novel.view',title,re.I):continue
   if fid in ['cn-world','cn-china','cn-finance','cn-society','un-zh','bbc-zh']:
    if re.search(AI_WORD,title,re.I):topic=AI
    elif re.search(OVERSEAS,title):topic=GLOBAL
    elif topic==WORLD and re.search(BIG,title):topic=EVENT
   if topic in [VISION,CROSS]:
    summary=re.sub(r'^arXiv:\S+\s+(?:Announce Type:.*?Abstract:\s*)?', '',summary or '')
   rows.append(article(topic,title,src,kind,url,pub.isoformat(),summary))
 news=state/'output/news'/(date.date().isoformat()+'.db')
 if news.is_file():
  with sqlite3.connect(news.as_uri()+'?mode=ro',uri=True) as db:
   for title,url,pid,when in db.execute("select title,url,platform_id,last_crawl_time from news_items where platform_id in ('thepaper','cls-hot') order by rank"):
    src,domain=('澎湃新闻','thepaper.cn') if pid=='thepaper' else ('财联社','cls.cn')
    if not host_ok(url,domain):continue
    topic=AI if re.search(AI_WORD,title,re.I) else GLOBAL if re.search(OVERSEAS,title) else None
    if topic:rows.append(article(topic,title,src,'媒体报道 · 热榜采集',url,date.strftime('%Y-%m-%dT')+when.replace('-',':')+'+08:00',detail='采集时间'))
 return rows

def fetch(url,headers=None):
 req=Request(url,headers={'User-Agent':'Mozilla/5.0',**(headers or {})})
 with urlopen(req,timeout=12) as res:return res.read()
def national_statistics(date):
    from html.parser import HTMLParser
    from urllib.parse import urljoin
    base='https://www.stats.gov.cn/sj/zxfb/'
    class Releases(HTMLParser):
        def __init__(self):
            super().__init__()
            self.articles=[]
        def handle_starttag(self,tag,attrs):
            if tag!='a':return
            a=dict(attrs);title=a.get('title','');href=a.get('href','')
            match=re.fullmatch(r'\./\d{6}/t(\d{8})_\d+\.html',href)
            if not match or not title or 'pc_1600' not in a.get('class','').split():return
            stamp=datetime.strptime(match[1],'%Y%m%d').replace(tzinfo=CST)
            if not 0<=(date.date()-stamp.date()).days<=14:return
            topic=HOME if re.search('妇女|儿童|人口|居民健康',title) else ECON
            self.articles.append(article(topic,title,'国家统计局','统计发布',urljoin(base,href),stamp.isoformat()))
    reader=Releases()
    try:reader.feed(fetch(base).decode('utf-8'))
    except (OSError,ValueError):return []
    return reader.articles
