"""Install the native launcher and user-level macOS services."""
from pathlib import Path
import fcntl
import os
import plistlib
import shutil
import socket
import subprocess
import sys
import tempfile

READER = 'io.orbitbrief.reader'
SCHEDULE = 'io.orbitbrief.refresh'
APP_ID = 'io.orbitbrief.desktop'
PORT = 18742
repo, base = map(Path, sys.argv[1:3])
home = Path.home()
state = base/'state/trendradar'
desktop = home/'Desktop'
bundle = desktop/'轨道日报.app'
log_link = desktop/'轨道日报日志'
agents = home/'Library/LaunchAgents'
gui = f'gui/{os.getuid()}'
python = base/'TrendRadar/.venv/bin/python'
info_file = bundle/'Contents/Info.plist'


def run(*args, **kwargs):
    return subprocess.run(list(map(str,args)), check=True, **kwargs)


def registered(label):
    return subprocess.run(['/bin/launchctl','print',f'{gui}/{label}'],
                          stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL).returncode==0


def prepare():
    if bundle.exists():
        if not info_file.is_file() or plistlib.loads(info_file.read_bytes()).get('CFBundleIdentifier')!=APP_ID:
            raise SystemExit('桌面已有同名文件，请先将它移到其他位置。')
    if not registered(READER):
        with socket.socket() as probe:
            try:
                probe.bind(('127.0.0.1',PORT))
            except OSError:
                raise SystemExit(f'本机端口 {PORT} 已占用，安装已暂停。') from None
    for label in (READER,SCHEDULE):
        path=agents/(label+'.plist')
        if path.exists():
            old=plistlib.loads(path.read_bytes())
            if not old.get('ProgramArguments',[]) or not old['ProgramArguments'][0].startswith(str(base)+'/'):
                raise SystemExit(f'检测到与现有任务同名的 plist：{label}')


def install_bundle(destination):
    with tempfile.TemporaryDirectory(dir=base) as temp:
        build = Path(temp)
        contents = build/'轨道日报.app/Contents'
        (contents/'MacOS').mkdir(parents=True)
        (contents/'Resources').mkdir()
        run('xcrun','swiftc',repo/'macos/Launcher.swift','-framework','AppKit','-o',contents/'MacOS/OrbitBrief')
        iconset=build/'OrbitBrief.iconset'
        run('xcrun','swift',repo/'macos/DrawIcon.swift',iconset)
        run('iconutil','-c','icns',iconset,'-o',contents/'Resources/AppIcon.icns')
        info = {'CFBundleDevelopmentRegion':'zh_CN','CFBundleDisplayName':'轨道日报',
                'CFBundleExecutable':'OrbitBrief','CFBundleIconFile':'AppIcon',
                'CFBundleIdentifier':APP_ID,'CFBundleName':'轨道日报','CFBundlePackageType':'APPL',
                'CFBundleShortVersionString':'0.1.0','CFBundleVersion':'1','LSUIElement':True,
                'NSHighResolutionCapable':True}
        (contents/'Info.plist').write_bytes(plistlib.dumps(info))
        run('codesign','--force','--sign','-',contents.parent)
        run('codesign','--verify','--strict',contents.parent)
        shutil.copytree(contents.parent,destination,dirs_exist_ok=True)
        run('codesign','--verify','--strict',destination)


def agent(label, args, **settings):
    target = agents/(label+'.plist')
    plist = {
        'Label': label, 'ProgramArguments':[str(python), *map(str,args)],
        'WorkingDirectory': str(state),
        'Umask': 0o077,
        'StandardOutPath': str(state/(label+'.log')),
        'StandardErrorPath': str(state/(label+'.log')),
        **settings,
    }
    if registered(label):
        run('/bin/launchctl','bootout',f'{gui}/{label}')
    tmp=target.with_suffix('.new')
    tmp.write_bytes(plistlib.dumps(plist))
    tmp.replace(target)
    run('/bin/launchctl','enable',f'{gui}/{label}')
    run('/bin/launchctl','bootstrap',gui,target)


def main():
    os.umask(0o077)
    desktop.mkdir(exist_ok=True)
    agents.mkdir(exist_ok=True)
    state.mkdir(parents=True,exist_ok=True)
    (state/'logs').mkdir(exist_ok=True)
    prepare()
    with (state/'run.lock').open('a') as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise SystemExit('日报正在刷新，请等待它完成后再安装。') from None
        install_bundle(bundle)
        shutil.copytree(repo/'app', base/'bin', dirs_exist_ok=True,
                        ignore=shutil.ignore_patterns('__pycache__','*.pyc','.DS_Store'))
        if not log_link.exists() and not log_link.is_symlink():
            log_link.symlink_to(state/'logs',target_is_directory=True)
        agent(READER, [base/'bin/serve.py'], RunAtLoad=True, KeepAlive=True, ThrottleInterval=15)
        agent(SCHEDULE, [base/'bin/news.py','--scheduled'],
              StartCalendarInterval={'Hour':10,'Minute':0})
    run('open',bundle)
    print('安装完成。请在桌面的「轨道日报」中打开「API 接入」，保存后刷新。')


if __name__ == '__main__':
    main()
