import re
from desk_sources import AI,JOBS,VISION,CROSS,TOPICS

def shortlist(items):
 def rank(a):
  t=a['title']
  focused=a['topic'] in (CROSS,VISION) and re.search(r'Gaussian Splatting|3DGS',t,re.I)
  employment=a['topic']==JOBS and '3DGS' in a['detail']
  work=re.search(r'A new model|发布|新模型|开源|上线|训练|模型|芯片|research|new method|model|evaluation|benchmark',t,re.I)
  low=re.search(r'述评|访谈|访华记|Interview|speaks|中餐|调研活动|says|印象|花絮',t,re.I)
  primary_ai = a['topic']==AI and a['kind'] in ('企业发布','研究机构发布','高校报道') and bool(a['summary'])
  return (bool(employment or focused),not bool(low),bool(primary_ai),bool(work) if a['topic']==AI else False,a['date'],a['title'])
 result={topic:[] for topic in TOPICS}
 seen=set()
 for topic in TOPICS:
  candidates=sorted((a for a in items if a['topic']==topic),key=rank,reverse=True)
  # Give distinct publishers a place before filling remaining slots.
  first,rest=[],[]; sources=set()
  for a in candidates:
   if a['src'] not in sources:first.append(a);sources.add(a['src'])
   else:rest.append(a)
  for a in first+rest:
   norm=re.sub(r'[^\w]','',a['title']).casefold()
   identity=(a['url'],norm) if topic==JOBS else a['url']
   if identity in seen or (topic!=JOBS and norm in seen):continue
   seen.update([identity,norm]);result[topic].append(a)
   if len(result[topic]) >= (14 if topic==AI else 42 if topic==JOBS else 8):break
 return result
