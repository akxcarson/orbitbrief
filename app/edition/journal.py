"""One searchable Markdown file per local calendar day, retaining stories seen in earlier refreshes."""
from pathlib import Path
from urllib.parse import quote
import re

from deepseek import atomic
from desk_sources import JOBS, TOPICS


def line(s):
    return re.sub(r'\s+',' ',str(s)).strip().replace('\\','\\\\').replace('[','\\[').replace(']','\\]').replace('<','&lt;').replace('>','&gt;')


def sections(text):
    records={t:{} for t in TOPICS}
    for section in re.split(r'(?m)^## ',text)[1:]:
        heading,_,content=section.partition('\n')
        if heading.strip() not in records:continue
        for body in re.split(r'(?m)^### ',content)[1:]:
            block='### '+body.strip()
            link=re.search(r'(?m)^\[查看原文\]\(<([^>]+)>\)$',block)
            if link:records[heading.strip()][link[1]]=block
    return records


def save(items, now, directory):
    directory.mkdir(parents=True, exist_ok=True, mode=0o700)
    day=now.date().isoformat()
    path=directory/(day+'.md')
    try:
        previous=path.read_text()
    except FileNotFoundError:
        previous=''
    records=sections(previous) if previous.startswith('# 中文新闻日报 · '+day+'\n') else {t:{} for t in TOPICS}
    for a in items:
        uri=quote(a['url'],safe=':/?&=%+#@!$,;~*-._')
        body=['### '+line(a['headline']),'']
        if a['topic']==JOBS:
            body+=['- 单位：'+line(a['src'])+'（'+line(a['group'])+'，'+line(a['level'])+'）',
                   '- '+('公告' if a.get('notice') else '岗位')+'：'+line(a.get('official_role') or a['headline']),
                   '- 城市：'+line(a['city'])+' · 类型：'+line(a['mode'])+' · 状态：'+line(a['status']),'']
        else:body+=['来源：'+line(a['src']),'']
        body+=['**AI 摘要**　'+line(a['ai_summary']),'','[查看原文](<'+uri+'>)']
        records[a['topic']][uri]='\n'.join(body)
    count=sum(map(len,records.values()))
    result=['# 中文新闻日报 · '+day,'',f'最后更新 {now:%H:%M}（北京时间） · 当日累计 {count} 条','']
    for topic in TOPICS:
        result+=['## '+topic,'']
        for block in records[topic].values():result+=[block,'']
        if not records[topic]:result+=['本日暂无条目。','']
    text='\n'.join(result)+'\n'
    atomic(path,text)
    return path
