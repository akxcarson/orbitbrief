from collections import Counter
from datetime import datetime
from html import escape
from pathlib import Path
import re
import sys

from careers import CATEGORIES, collect_jobs
from deepseek import atomic, summarize
from desk_sources import AI, CST, JOBS, TOPICS, collect, national_statistics
from editorial import shortlist
from evidence import ASSETS, enrich
from journal import save
from pictures import finalize


def e(value):return escape(str(value),quote=True)


def story(a):
    photo=a['photo']
    source=a['src'].replace('MIT News','麻省理工学院新闻').replace('Google DeepMind','谷歌 DeepMind').replace('arXiv cs.CV','arXiv 计算机视觉')
    date=datetime.fromisoformat(a['date']).strftime('%m月%d日')
    job=bool(a.get('group'))
    meta='今日核验' if job else ('采集于 ' if a['detail']=='采集时间' else '')+date
    facts=''
    if job:
        pairs=[('招考类别' if a['notice'] else '单位层级',a['level']),('工作城市',a['city']),('招考方式' if a['notice'] else '岗位类型',a['mode']),('招考进度' if a['notice'] else '招聘状态',a['status'])]
        facts='<dl>'+''.join('<div><dt>'+e(k)+'</dt><dd>'+e(v)+'</dd></div>' for k,v in pairs)+'</dl>'
    caption=photo['caption'].replace(' · 主题资料图','（资料图）')
    credit=' · '.join(x for x in [caption,photo['author'],photo['license'].replace('Public domain','公有领域')] if x)
    if photo['file']:
        image=f'<img loading="lazy" src="{e(photo["file"])}" alt="{e(caption)}">'
    else:
        image=f'<div class="source-note"><b>{e(source)}</b><span>{e(a["headline"])}</span></div>'
    ratio=' class="document-image"' if ('截图' in caption or '论文' in caption or '资料卡' in caption) else ''
    material = ' · '.join(filter(None, [a.get('title', ''), a.get('evidence', '')]))
    return (f'<article class="story" data-topic="{e(a["topic"])}" data-group="{e(a.get("group",""))}"'
            f' data-chat-source="{e(material[:2500])}" hidden>'
            f'<div class="meta"><span>{e(source)}</span> · {e(a["kind"])} · {e(meta)}</div>'
            f'<h3>{e(a["headline"])}</h3><figure{ratio}>{image}'
            f'<figcaption><a href="{e(photo["url"])}" target="_blank" rel="noreferrer" title="{e(credit)}">{e(caption)}</a></figcaption></figure>'
            f'<section class="summary"><span>AI 摘要</span><p>{e(a["ai_summary"])}</p></section>{facts}'
            f'<footer><a href="{e(a["url"])}" target="_blank" rel="noreferrer">{"查看招考公告" if a.get("notice") else "查看招聘原文" if job else "阅读原文"} ↗</a></footer></article>')


def build(state):
    now=datetime.now(CST);day=now.date().isoformat()
    news=collect(state,now)+national_statistics(now)
    if not news or not any(a['topic']==AI for a in news):raise RuntimeError('本次新闻采集不完整')
    jobs,failures=collect_jobs(now)
    chosen=shortlist(news+jobs)
    items=[a for topic in TOPICS for a in chosen[topic]]
    enrich(items,state)
    model,edited=summarize(items,state,day)
    finalize(items,state,day)
    now=datetime.now(CST)
    if now.date().isoformat()!=day:raise RuntimeError('更新已跨日，等待下一期')
    counts=Counter(a['group'] for a in chosen[JOBS])
    def btn(cls,attr,value,label,count):
        return f'<button type="button" class="{cls}" data-{attr}="{e(value)}" aria-pressed="false">{e(label)} <small>{count}</small></button>'
    statuses='本次未能连接 '+ '、'.join(failures)+'。' if failures else ''
    sections={ 'DAY':day,'DATE':now.strftime('%Y年%m月%d日'),'WEEK':'星期'+'一二三四五六日'[now.weekday()],
               'TIME':now.strftime('%H:%M'),'MODEL':e(model),'TOTAL':str(len(items)),
               'TABS': ''.join(btn('tab','filter',t,t,len(chosen[t])) for t in TOPICS),
               'GROUPS':btn('group','group','','全部',len(chosen[JOBS]))+''.join(btn('group','group',x,x,counts[x]) for x in CATEGORIES),
               'STATUS':e(statuses),'STORIES':''.join(story(a) for a in items)}
    template=(ASSETS/'edition.html').read_text()
    page=re.sub(r'@@([A-Z]+)@@',lambda m:sections[m[1]],template)
    published=state/'output/reading/daily.html'
    for a in chosen[JOBS]:
        a['official_role']=a['title'] if re.search('[\u3400-\u9fff]',a['title']) else a['headline']
    save(items,now,state/'logs')
    atomic(published,page)
    print('配图核验 '+str(dict(Counter('资料照片' if '（资料图）' in a['photo']['caption'] else a['photo']['caption'] for a in items))),flush=True)
    original=sum(a['photo']['caption']=='原文配图' for a in items)
    print(f'已发布 {day}，共 {len(items)} 条，模型本次编辑 {edited} 条。原文配图 {original} 张。',flush=True)
    print('；'.join(t+' '+str(len(chosen[t])) for t in TOPICS),flush=True)


if __name__=='__main__':
    try:build(Path(sys.argv[1]))
    except RuntimeError as err:
        print(str(err),file=sys.stderr);sys.exit(1)
    except PermissionError as err:
        print('日报生成失败（无权写入 '+str(Path(err.filename).parent if err.filename else '日报目录')+'）',file=sys.stderr);sys.exit(1)
    except Exception as err:
        print('日报生成失败（'+type(err).__name__+'）',file=sys.stderr);sys.exit(1)
