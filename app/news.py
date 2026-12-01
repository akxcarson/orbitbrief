#!/usr/bin/python3
"""Run TrendRadar from launchd or a terminal and publish a self-contained local reading workflow."""
import fcntl
import os
import subprocess
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

from edition.deepseek import local_credentials

CST=timezone(timedelta(hours=8))


def main():
    os.umask(0o077)
    root=Path(__file__).resolve().parent.parent
    state=root/'state/trendradar'
    edition=state/'output/reading/daily.html'
    lock=(state/'run.lock').open('a')
    try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
    except BlockingIOError:return 0
    now=datetime.now().astimezone()
    if '--scheduled' in sys.argv:
        if now.hour<10:return 0
        if edition.is_file():
            last=datetime.fromtimestamp(edition.stat().st_mtime).astimezone()
            if last.date()==now.date() and last.hour>=10:return 0
    env=dict(HOME=str(Path.home()),PATH='/usr/bin:/bin',LANG='en_US.UTF-8',TZ='Asia/Shanghai',BROWSER='/usr/bin/true',PYTHONUNBUFFERED='1',LITELLM_LOCAL_MODEL_COST_MAP='True',PYTHONUTF8='1',AI_ANALYSIS_ENABLED='false')
    with (state/'last-run.log').open('w') as log:
        def note(s):print(datetime.now(CST).strftime('%F %T'),s,file=log,flush=True)
        note('开始采集本机日报。')
        try:
            profile = local_credentials(state)
        except RuntimeError:
            note('模型 API 配置缺失或不匹配，保留上一期。');return 1
        raw=state/'output/html/latest/daily.html'
        before=raw.stat().st_mtime_ns if raw.exists() else None
        # Only the editor receives credentials. The collector's third-party diagnostics are never persisted.
        try:
            code=subprocess.run([root/'TrendRadar/.venv/bin/python','-m','trendradar'],cwd=state,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,timeout=720).returncode
            if code or not raw.exists() or raw.stat().st_mtime_ns==before:
                note('新闻采集未完成，保留上一期。');return 1
            note('TrendRadar 采集完成。')
            env.update(AI_API_BASE=profile.endpoint,AI_API_KEY=profile.key,AI_MODEL=profile.model)
            result=subprocess.run([sys.executable,root/'bin/edition/reader.py',state],cwd=state,env=env,capture_output=True,text=True,errors='replace',timeout=1600)
            for line in (result.stdout+'\n'+result.stderr).splitlines():
                if line.startswith(('开始逐条编辑','配图核验','已发布','AI 要闻 ','模型 API ','日报生成失败','本次新闻采集','未取得任何日报条目','更新已跨日')):note(line.replace(profile.key,'[已隐藏]'))
            if result.returncode:note('本次未发布，保留上一期。');return 1
        except (subprocess.TimeoutExpired,OSError) as err:
            note('本次未完成（'+type(err).__name__+'），保留上一期。');return 1
        return 0

if __name__=='__main__':sys.exit(main())
