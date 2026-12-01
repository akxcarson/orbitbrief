"""Collect public hiring listings from employers, university job boards and exam offices."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from html import unescape
from urllib.parse import urlencode, urljoin
import json
import re

from desk_sources import CST, JOBS, article, fetch, plain

CATEGORIES = ['央企','地方国企','外企','民企','科研机构','军队文职','公务员']
SKILLS = [('3DGS',r'3DGS|Gaussian Splatting|高斯泼溅'),('三维重建',r'三维重建|3D.?重建|3D reconstruction'),('视觉',r'视觉|vision|CV/ML'),('SLAM',r'SLAM'),('点云',r'点云|point cloud'),('渲染',r'渲染|rendering'),('仿真',r'仿真|simulation'),('船舶',r'船舶|造船'),('轮机',r'轮机|热能与动力'),('海洋工程',r'海工|海洋工程')]


def listing(date, group, employer, level, role, city, mode, url, facts, status, notice=False):
    item = article(JOBS, role, employer, '招考公告' if notice else '招聘信息', url, date.isoformat(), facts)
    item.update(group=group, level=level, city=city or '原文未注明', mode=mode, status=status, notice=notice,
                detail=' · '.join([level, city or '原文未注明城市', mode, status]))
    return item


def lab(date):
    base='https://www.shlab.org.cn'
    result={}
    for word in ['三维','3D']:
        params=dict(mode='campus',jobFunction='',location='',jobType='',subject='',keyword=word,page_token='',limit=7)
        data=json.loads(fetch(base+'/api/getJobList?'+urlencode(params),{'Referer':base+'/joinus/campus','X-Requested-With':'XMLHttpRequest'}))
        if data.get('errno')!=0: raise ValueError()
        for row in data['data']['items']:
            desc=plain(row.get('description','')+' '+row.get('requirement',''))
            tags=[k for k,p in SKILLS if re.search(p,desc,re.I)]
            if not tags or row.get('job_active_status')!=1:continue
            city=(row.get('address') or {}).get('city',{}).get('name',{}).get('zh_cn','')
            role=row['title']
            mode='实习' if '实习' in role else '正式 · 校招' if '校招' in role else '校园招聘 · 类型待核实'
            result[row['id']]=listing(date,'科研机构','上海人工智能实验室','人工智能研究机构',role,city,mode,base+'/joinus/detail/'+str(row['id'])+'?mode=campus','匹配方向：'+'、'.join(tags)+'。'+desc[:650],'官网在列')
    return list(result.values())[:8]


def baidu_feature(date):
    url='https://talent.baidu.com/jobs/detail/INTERN/2b4ed3a2-7caf-4b57-8d03-a654eafce4e7'
    text=plain(fetch(url).decode())
    if not all(w in text for w in ['J73333','申请职位','3DGS']) or '停止招聘' in text:return []
    return [listing(date,'民企','百度','上市科技公司','数据合成方向（实习）','北京','实习',url,'岗位涉及 3DGS、NeRF 和三维重建。','官网有申请入口')]


def baidu(date):
    rows={}
    try:
        for a in baidu_feature(date):rows[a['url']]=a
    except (OSError,ValueError):pass
    base='https://talent.baidu.com'
    for kind in ('INTERN','GRADUATE'):
        url=base+'/jobs/list?'+urlencode({'recruitType':kind})
        try:
            source=fetch(url).decode()
            data=json.JSONDecoder().raw_decode(source.split('"listDetailData":',1)[1])[0]
            if ('"recruitType":"'+kind+'","postList"') not in source:continue
        except (OSError,ValueError,IndexError):continue
        for r in data:
            t=r.get('name','')
            if not re.search(r'算法|三维|渲染|仿真|感知|点云|部署|数据合成|深度学习|大模型|搜索架构|计算机视觉|SLAM|机器人|C\+\+',t,re.I):continue
            ident=r.get('postId','')
            if not re.fullmatch('[0-9a-f-]{36}',ident):continue
            uri=base+'/jobs/detail/'+kind+'/'+ident
            facts=plain(r.get('workContent','')+' '+r.get('serviceCondition',''))[:600]
            rows[uri]=listing(date,'民企','百度','上市科技公司',t,r.get('workPlace',''),'实习' if kind=='INTERN' else '正式 · 校招',uri,facts,'官网在列')
    return list(rows.values())[:7]

def cssc(date):
    base='https://cssc.zhiye.com'
    rows=[]
    for page in (1,3,4):
        source=fetch(base+'/campus/?PageIndex='+str(page)).decode()
        for tr in re.findall(r'<tr\b[^>]*>(.*?)</tr>',source,re.S|re.I):
            link=re.search(r'<a title="([^"]+)" href="(/zpdetail/[^"]+)"',tr)
            cells=re.findall(r'<td title="([^"]+)"',tr)
            posted=re.search(r'\d{4}-\d\d-\d\d',tr)
            if not link or len(cells)<2 or not posted:continue
            title=unescape(link[1])
            if not re.search('智能船舶|船舶设计|轮机|海洋工程|软件开发|船体设计|船舶电气|动力装置',title):continue
            if not 0<=(date.date()-datetime.fromisoformat(posted[0]).date()).days<=180:continue
            company,city=cells[:2]
            rows.append(listing(date,'央企',company,'中国船舶集团成员单位',title,'、'.join(dict.fromkeys(city.split(','))),'正式 · 校招' if '校招' in title or '应届' in title else '校园招聘 · 类型待核实',urljoin(base,link[2]),'职位列于中国船舶集团校园招聘站。公告日期 '+posted[0]+'。','官网在列，投递状态待确认'))
    return sorted(rows,key=lambda x:'智能船舶' not in x['title'])[:7]


def apple(date):
    base='https://jobs.apple.com'
    source=fetch(base+'/en-us/search?location=china-CHNC&team=vision-par-ordinateur-MLAI-CV').decode()
    pattern=r'<a[^>]*href="(/en-us/details/[^"]+)"[^>]*>([^<]+)</a></h3>(.{0,1500}?)<span id="search-store-name-container-[^"]+">([^<]+)</span>'
    cities={'Beijing':'北京','Shanghai':'上海','Shenzhen':'深圳','Suzhou':'苏州','Hangzhou':'杭州','Hong Kong':'香港'}
    rows=[]
    for path,title,_,city in re.findall(pattern,source,re.S):
        title=unescape(title)
        if not re.search(r'vision|CV/ML|perception|image|camera|3D|imaging|photograph',title,re.I):continue
        mode='实习' if re.search('intern',title,re.I) else '用工类型待核实'
        rows.append(listing(date,'外企','苹果公司','跨国上市科技公司',title,cities.get(city,plain(city)),mode,urljoin(base,unescape(path)),'职位属于苹果中国区招聘列表。','官网在列'))
    return rows[:4]


def gzport(date):
    base='https://career.scnu.edu.cn'
    headers={'X-Requested-With':'XMLHttpRequest','Referer':base+'/detail/company?company_id=23505'}
    listing_url=base+'/detail/get_job_list?company_id=23505&page=1&pagesize=30'
    data=json.loads(fetch(listing_url,headers))
    result=[]
    for entry in data['data']['items']:
        if not re.search('信息|数字|轮机|航海|船舶|设备|自动化|港口运营',entry['job_name']):continue
        if not str(entry['publish_id']).isdigit():continue
        url=base+'/detail/job?id='+str(entry['publish_id'])
        source=fetch(url).decode()
        job=json.JSONDecoder().raw_decode(source.split('"job":',1)[1])[0]
        if job['company_name']!='广州港集团有限公司' or job['job_status']!='招聘中':continue
        if job.get('end_time') and date.date()>datetime.strptime(job['end_time'],'%Y年%m月%d日').date():continue
        mode='实习' if job.get('is_practice') else '正式'
        result.append(listing(date,'地方国企',job['company_name'],'广州市属港口集团',job['job_name'],job['city_name'],mode,url,'单位在华南师范大学就业网发布。专业方向：'+job['about_major']+'。'+plain(job.get('description',''))[:280],'高校就业网标注招聘中'))
    return result


def public_notices(date):
    base='https://81rc.81.cn'
    source=fetch(base+'/wzry/index.html').decode()
    matches=re.findall(r'<a\s+href="(https?://81rc\.81\.cn/wzry/gzdt/\d+.html)"[^>]*>\s*([^<]+?)\s*</a>',source)
    for link,title in matches:
        if '公开招考公告' not in title:continue
        year=re.search(r'20\d{2}',title)
        if not year or int(year[0])<date.year:continue
        status='本轮网上报名已截止' if '16497823.html' in link and date.date()>datetime(2026,11,10).date() else '报名时间见公告'
        return [listing(date,'军队文职','军队人才网','军队文职公开招考',plain(title),'各地，按职位表','文职招考公告',link.replace('http:','https:'),'公告汇总，具体岗位名称、城市、学历和专业以职位表为准。',status,True)]
    return []


def maritime_notices(date):
    base='https://www.sh.msa.gov.cn'
    source=fetch(base+'/ryklu/index.jhtml').decode()
    matches=re.findall(r'<a href="(/ryklu/\d+.jhtml)">\s*<span class="listText">(.*?)</span>\s*<span class="listTime">(.*?)</span>',source,re.S)
    for link,title,posted in matches:
        title=plain(title).lstrip(':： ')
        if not re.search('考录公务员|考试录用公务员|招考公务员',title) or '公示' in title:continue
        if not 0<=(date.date()-datetime.fromisoformat(posted).date()).days<=150:continue
        status='本轮国考报名已截止' if '107800' in link and date.date()>datetime(2026,10,24).date() else '招考进度以原公告为准'
        return [listing(date,'公务员','交通运输部直属海事系统','中央机关直属海事系统',title,'各地，按职位表','公务员招考公告',urljoin(base,link),'来源为上海海事局人事考录栏目；公告日期 '+posted+'。',status,True)]
    return []


def collect_jobs(date):
    sources=[('上海人工智能实验室',lab),('百度',baidu),('中国船舶',cssc),('苹果',apple),('广州港',gzport),('军队人才网',public_notices),('上海海事局',maritime_notices)]
    def run(pair):
        name,read=pair
        try:return read(date), ''
        except (OSError,ValueError,KeyError,TypeError,IndexError):return [],name
    rows=[]; failed=[]
    with ThreadPoolExecutor(max_workers=6) as pool:
        for items,error in pool.map(run,sources):
            rows.extend(items)
            if error:failed.append(error)
    return rows,failed
