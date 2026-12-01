"""Create the private TrendRadar configuration for a new OrbitBrief installation."""
from pathlib import Path
import json
import shutil
import sys

import yaml

repo, upstream, state = map(Path, sys.argv[1:4])
target = state / 'config'
target.mkdir(parents=True, exist_ok=True)

if not (target / 'config.yaml').exists():
    source = upstream / 'config'
    shutil.copytree(source, target, dirs_exist_ok=True)
    config = yaml.safe_load((source / 'config.yaml').read_text())
    config['app'].update(timezone='Asia/Shanghai', show_version_update=False)
    config['schedule']['enabled'] = False
    config['rss'].update(enabled=True, feeds=json.loads((repo/'config/rss-feeds.json').read_text()))
    config['platforms'].update(enabled=True, sources=[
        {'id':'thepaper','name':'澎湃新闻','expected_domain':'thepaper.cn'},
        {'id':'cls-hot','name':'财联社热门','expected_domain':'cls.cn'},
    ])
    config['filter']['method'] = 'keyword'
    config['report'].update(mode='daily', display_mode='keyword')
    config['storage'].update(backend='local', formats={'sqlite': True, 'txt': False, 'html': True})
    config['storage']['local'].update(data_dir='output', retention_days=30)
    config['storage']['pull']['enabled'] = False
    for field in ('notification', 'web_search', 'ai_analysis', 'ai_translation'):
        config[field]['enabled'] = False
    config['ai'].update(api_key='', api_base='', model='')
    config['advanced']['rss']['timeout'] = 16
    config['display']['regions'].update(web_search=False, standalone=False, ai_analysis=False)
    (target/'config.yaml').write_text(yaml.safe_dump(config, allow_unicode=True, sort_keys=False))
    shutil.copyfile(repo/'config/frequency_words.txt', target/'frequency_words.txt')
