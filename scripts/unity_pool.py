"""Three shared Editor positions, including the user. Windows, Python 3.11+, psutil."""
import _winapi
import argparse
import ctypes as ct
from ctypes import wintypes as wt
from contextlib import contextmanager
import hashlib
import json
import mmap
import os
from pathlib import Path
import re
import secrets
import subprocess as sp

import psutil

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / 'unity-pool.json').read_text(encoding='utf-8-sig'))


def git(root, *args):
    return sp.check_output(['git', '-C', root, *args], encoding='utf8').strip()


COMMON = Path(git(HERE, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
MAIN = Path(git(HERE, 'worktree', 'list', '--porcelain').splitlines()[0][9:])
SLOTS = ('1', '2', '3')
STATE = COMMON / 'unity-pool.json'
SCOPE = 'Local\\unity-' + hashlib.sha256(str(COMMON).lower().encode()).hexdigest()[:24]
K = ct.WinDLL('kernel32', use_last_error=True)
K.CreateMutexW.restype = K.CreateEventW.restype = wt.HANDLE
K.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
for fn in (K.ReleaseMutex, K.SetEvent):
    fn.argtypes = [wt.HANDLE]
mutex = K.CreateMutexW(None, False, SCOPE)
# All dispatchers share the current event name while any dispatcher is alive.
generation = mmap.mmap(-1, 16, tagname=SCOPE + '-generation')
if not mutex:
    raise ct.WinError(ct.get_last_error())


def require(ok, message):
    if not ok:
        raise SystemExit(message)


@contextmanager
def locked():
    require(K.WaitForSingleObject(mutex, -1) in (0, 128), 'Mutex failed')
    try:
        yield json.loads(STATE.read_text()) if STATE.exists() else {}
    finally:
        K.ReleaseMutex(mutex)


def change_event():
    # Called under the mutex. A late waiter keeps its own handle to the
    # signalled generation even after new waiters start using the next one.
    event = K.CreateEventW(None, True, False, SCOPE + '-' + generation[:].hex())
    if not event:
        raise ct.WinError(ct.get_last_error())
    return event


def save(state, wake=False):
    tmp = STATE.with_suffix('.tmp')
    tmp.write_text(json.dumps(state, indent=2))
    tmp.replace(STATE)
    if wake:
        event = change_event()
        try:
            if not K.SetEvent(event):
                raise ct.WinError(ct.get_last_error())
            generation[:] = secrets.token_bytes(16)
        finally:
            _winapi.CloseHandle(event)


def checkout(n):
    return Path.home() / '.codex/worktrees' / f"{CFG['prefix']}-{n}" / MAIN.name


def project(n):
    return checkout(n) / CFG['project']


def editors(path):
    for proc in psutil.process_iter(['name']):
        if (proc.info['name'] or '').lower() != 'unity.exe':
            continue
        try:
            args = proc.cmdline()
            for i, v in enumerate(args[:-1]):
                if v.lower() == '-projectpath' and Path(args[i+1]).resolve() == path.resolve():
                    if not any(x.lower().startswith('assetimportworker') for x in args):
                        yield proc
                    break
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue


def verify(n):
    root = checkout(n)
    require(root.resolve() != MAIN.resolve() and
            Path(git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')) == COMMON
            and Path(git(root, 'rev-parse', '--show-toplevel')) == root.resolve(),
            'Unexpected worktree')
    require(project(n).resolve().is_relative_to(root.resolve()), 'Invalid project path')


def offline(n):
    verify(n)
    require(not list(editors(project(n))) and not (project(n)/'Temp/UnityLockfile').exists(),
            'Editor open or UnityLockfile present. Close normally and verify.')


def pipeline(n, install):
    """Optional session-only CLI support. Never overwrite unrelated package edits."""
    version = CFG.get('pipeline')
    p = project(n)
    marker = p/'Library/agent-pipeline.txt'
    manifest = p/'Packages/manifest.json'
    lock = p/'Packages/packages-lock.json'
    package = 'com.unity.pipeline'
    if install:
        data = json.loads(manifest.read_bytes())
        if not version or package in data['dependencies']:
            return
        require(not git(p, 'status', '--porcelain', '--', 'Packages/manifest.json',
                        'Packages/packages-lock.json'), 'Finish package changes first')
        marker.write_text(version)
        data['dependencies'][package] = version
        manifest.write_text(json.dumps(data, indent=2, ensure_ascii=False)+'\n', encoding='utf8')
    elif marker.exists():
        version = marker.read_text()
        for f in (manifest, lock):
            rel = f.relative_to(checkout(n)).as_posix()
            require(not git(p, 'diff', '--cached', '--name-only', '--', str(f)), 'Review staged package')
            before = json.loads(git(checkout(n), 'show', 'HEAD:'+rel))
            now = json.loads(f.read_bytes())
            deps = now['dependencies']
            if package in deps and package not in before['dependencies']:
                item = deps.pop(package)
                require((item if f == manifest else item['version']) == version, 'Pipeline version changed')
                cecil = 'com.unity.nuget.mono-cecil'
                if f == lock and cecil in before['dependencies'] and deps[cecil]['depth'] == 1:
                    deps[cecil]['depth'] = before['dependencies'][cecil]['depth']
            require(now == before, f'Review other package changes in {f}')
        git(p, 'restore', '--worktree', '--', 'Packages/manifest.json', 'Packages/packages-lock.json')
        marker.unlink()


def clean(n):
    offline(n)
    root = checkout(n)
    for name in ['MERGE_HEAD', 'CHERRY_PICK_HEAD', 'rebase-merge', 'rebase-apply', 'REVERT_HEAD']:
        require(not Path(git(root, 'rev-parse', '--path-format=absolute', '--git-path', name)).exists(),
                'Git operation pending')
    pipeline(n, False)
    # Import removes these orphan sidecars. Restore only missing, unstaged
    # entries whose asset is still absent. Never overwrite an existing file.
    deleted = git(root, 'ls-files', '--deleted').splitlines()
    for path in CFG.get('orphanMeta', []):
        f = project(n)/asset(n,path)
        rel = f.relative_to(root).as_posix()
        if (rel in deleted and path.endswith('.meta') and not f.with_suffix('').exists()
                and not git(root, 'diff','--cached','--name-only','--',rel)):
            git(root,'restore','--worktree','--',rel)
    # A no-op Unity save can convert CRLF to LF. Compare the exact
    # normalized content before restoring checkout line endings.
    for rel in git(root, 'ls-files', '-m', '-z').split(chr(0)):
        if not rel or not rel.endswith(('.asset', '.json', '.renderTexture')):
            continue
        file = root/rel
        if not file.is_file() or file.is_symlink() or file.stat().st_size > 8_000_000:
            continue
        if git(root,'diff','--cached','--name-only','--',rel):
            continue
        base = sp.check_output(['git','-C',root,'show','HEAD:'+rel])
        content = file.read_bytes().replace(b'\r\n',b'\n')
        if content == base or (rel == (project(n)/'ProjectSettings/ProjectSettings.asset').relative_to(root).as_posix()
                and [git(root,'rev-parse','HEAD:'+rel),git(root,'hash-object',rel)] == CFG.get('generatedSettings')):
            git(root,'restore','--worktree','--',rel)
    dirty = git(root, 'status', '--porcelain', '--untracked-files=all')
    require(not dirty, 'Review worktree changes first:\n' + dirty[:1500])


def capacity():
    main = list(editors(MAIN / CFG['project']))
    return len(SLOTS) - bool(main), main


def wait_for_change(changed, processes, timeout=_winapi.INFINITE):
    # Wait on the actual Unity processes as well as release/unlock. The user
    # closing Unity does not go through the dispatcher and cannot signal it.
    handles = [changed]
    try:
        for proc in processes:
            try:
                handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE, False, proc.pid)
            except OSError as exc:
                if exc.winerror == 87:  # exited before OpenProcess
                    return
                raise
            handles.append(handle)
            if not proc.is_running():  # PID may already have been reused
                return
        _winapi.WaitForMultipleObjects(handles, False, timeout)
    finally:
        for handle in handles[1:]:
            _winapi.CloseHandle(handle)


def current_owner():
    # The PowerShell parent exits after every command. Codex hosts many threads.
    thread = os.environ.get('CODEX_THREAD_ID', '')
    if not re.fullmatch(r'[0-9a-fA-F-]{36}', thread):
        return None
    home = Path(os.environ.get('CODEX_HOME') or Path.home()/'.codex')
    try:
        log, = (home/'sessions').glob(f'*/*/*/rollout-*-{thread}.jsonl')
        host = next(p for p in psutil.Process().parents() if p.name().lower() == 'codex.exe')
        return dict(thread=thread, log=str(log), offset=log.stat().st_size,
                    pid=host.pid, started=host.create_time())
    except (OSError, psutil.Error, StopIteration, ValueError):
        return None


def owner_status(owner):
    if not owner:
        return 'unknown'
    try:
        # Only lifecycle events written after take count. A subsequent turn
        # can resume a task even if the original app process has exited.
        with Path(owner['log']).open('rb') as stream:
            if stream.seek(0, 2) < owner['offset']:
                return 'unknown'
            stream.seek(owner['offset'])
            status = None
            for line in stream:
                if not line.endswith(b'\n'):
                    return 'unknown'
                if b'"event_msg"' not in line[:200]:
                    continue
                event = json.loads(line)
                if event.get('type') != 'event_msg':
                    continue
                kind = event['payload']['type']
                if kind == 'task_started':
                    status = 'active'
                elif kind in ('turn_aborted', 'task_complete'):
                    status = 'stopped'
            if status:
                return status
        try:
            host = psutil.Process(owner['pid'])
            return 'active' if host.create_time() == owner['started'] else 'stopped'
        except psutil.NoSuchProcess:
            return 'stopped'
    except (OSError, ValueError, KeyError, TypeError, psutil.Error):
        return 'unknown'


def park(state, n):
    root = checkout(n)
    entry = state[n]
    offline(n)
    require(git(root, 'branch', '--show-current') == entry['branch'], 'Unexpected branch')
    saved = root.with_name('saved-' + secrets.token_hex(4))
    require(not saved.exists(), 'Archive path already exists')
    git(MAIN, 'worktree', 'move', str(root), str(saved))
    del state[n]
    save(state, True)
    print('Saved', entry['branch'], 'in', saved, flush=True)


def recover_stopped(state, skip=None):
    for n, entry in list(state.items()):
        if n == skip or entry.get('phase') == 'review' or not entry.get('owner'):
            continue
        if list(editors(project(n))):
            continue
        if entry['owner'].get('thread') == os.environ.get('CODEX_THREAD_ID', ''):
            continue
        if owner_status(entry['owner']) != 'stopped':
            continue
        try:
            park(state, n)
        except (SystemExit, sp.CalledProcessError) as exc:
            print('Cannot recover slot', n, exc, flush=True)


def acquire(state, args):
    branch = 'codex/' + args.task
    require(re.fullmatch('[a-z0-9][a-z0-9-]{0,62}', args.task), 'Use a short lower-case slug')
    recover_stopped(state)
    require(all(v['branch'] != branch for v in state.values()), 'Task already leased')
    limit, main = capacity()
    if len(state) >= limit:
        args.wait_for = list(main)
        for n, entry in state.items():
            running = list(editors(project(n)))
            args.wait_for.extend(running)
        return False
    unmanaged = []
    for n in SLOTS:
        if n in state:
            continue
        root = checkout(n)
        if not root.exists():
            git(MAIN, 'worktree', 'add', '--detach', str(root), args.start)
            print('Attach worktree:', root)
        verify(n)
        if list(editors(project(n))) or (project(n)/'Temp/UnityLockfile').exists():
            unmanaged.append(n)
            continue
        require(not git(root, 'branch', '--show-current'), 'Unmanaged branch in slot')
        clean(n)
        if args.resume:
            git(root, 'switch', '--no-guess', branch)
        else:
            git(root, 'switch', '--no-track', '-c', branch, args.start)
        state[n] = dict(branch=branch, key=secrets.token_hex(12), files=[], phase='work', owner=current_owner())
        save(state)
        print(n, project(n), state[n]['key'], flush=True)
        return True
    require(not unmanaged, f'Check unleased open editors: {unmanaged}')
    return False


def asset(n, path):
    p = project(n).resolve()
    f = (p / path).resolve()
    require(f.is_relative_to(p) and f != p, 'Path outside Unity project')
    return f.relative_to(p).as_posix()


def launch(n, entry, focus):
    p = project(n)
    version = (p/'ProjectSettings/ProjectVersion.txt').read_text().splitlines()[0].split()[1]
    exe = Path(os.environ.get('UNITY_HUB_EDITORS', r'C:\Program Files\Unity\Hub\Editor')) / version / 'Editor/Unity.exe'
    require(exe.is_file(), f'Install {version} or set UNITY_HUB_EDITORS')
    title = f"Agent {n} / {entry['branch']}"
    if focus:
        path = asset(n, focus)
        require(path.startswith('Assets/') and path.endswith(('.unity', '.prefab')) and
                (p/path).is_file() and '\n' not in path, 'Expected scene or prefab')
        title += '\n' + path
    helper = p/'Assets/Editor/CodexAgentWindow.cs'
    require(helper.parent.is_dir(), 'Create and track Assets/Editor with its meta first')
    source = (HERE/'AgentWindow.cs').read_bytes()
    if helper.exists():
        require(helper.read_bytes().splitlines() == source.splitlines(), 'Review existing helper')
    require(not git(checkout(n), 'ls-files', str(helper)), 'Helper path tracked')
    exclude = COMMON/'info/exclude'
    rule = '/' + helper.relative_to(checkout(n)).as_posix()
    if not exclude.exists() or rule not in exclude.read_text().splitlines():
        exclude.parent.mkdir(exist_ok=True)
        with exclude.open('a') as out:
            print('', rule, rule+'.meta', sep='\n', file=out)
    if not helper.exists():
        helper.write_bytes(source)
    (p/'Library').mkdir(exist_ok=True)
    (p/'Logs').mkdir(exist_ok=True)
    (p/'Library/agent-window.txt').write_text(title, encoding='utf8')
    pipeline(n, True)
    args = [exe, '-projectPath', p, '-logFile', p/'Logs/agent.log']
    if CFG['target']:
        args += ['-buildTarget', CFG['target']]
    for flag, key in [('desiredWorkerCount','workers'), ('standbyWorkerCount','standby'),
                      ('idleWorkerShutdownDelay','idleMs'), ('job-worker-count','jobs')]:
        args += ['-'+flag, str(CFG[key])]
    proc = sp.Popen(args, cwd=p, creationflags=sp.CREATE_NEW_PROCESS_GROUP)
    print('PID', proc.pid, p, flush=True)
    memory()


def memory():
    available = psutil.virtual_memory().available >> 20
    print('Available MiB', available, 'LOW' if available < CFG['lowMiB'] else 'OK')
    for path in [MAIN/CFG['project'], *(project(n) for n in SLOTS)]:
        for proc in editors(path):
            total = commit = 0
            for child in [proc] + proc.children(recursive=True):
                try:
                    info = child.memory_full_info()
                    total += info.uss
                    commit += info.private
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            print(path, proc.pid, 'private RAM MiB', total >> 20, 'commit MiB', commit >> 20)

def focus_editor(n):
    processes = list(editors(project(n)))
    require(len(processes) == 1, 'Expected one running Unity Editor for this slot')
    proc = processes[0]
    print('Unity slot', n, 'PID', proc.pid)
    handle = int(sp.check_output([
        'powershell.exe', '-NoProfile', '-Command',
        f'(Get-Process -Id {proc.pid}).MainWindowHandle.ToInt64()'
    ]))
    user = ct.WinDLL('user32')
    hwnd = wt.HWND(handle)
    owner = wt.DWORD()
    user.GetWindowThreadProcessId(hwnd, ct.byref(owner))
    require(proc.is_running() and owner.value == proc.pid, 'Unity window is not ready')
    if user.IsIconic(hwnd):
        user.ShowWindowAsync(hwnd, 9)  # SW_RESTORE
    if not user.SetForegroundWindow(hwnd):
        user.FlashWindow(hwnd, True)
        print('Windows blocked focus. Select the Unity window on the taskbar.')


def perform(state, args):
    if args.action == 'status':
        limit, main = capacity()
        print('Main PID:', [p.pid for p in main], 'Agent leases:', len(state), 'Limit:', limit)
        for n in SLOTS:
            entry = state.get(n, {})
            pids = [p.pid for p in editors(project(n))]
            print(n, project(n), pids, {k:v for k,v in entry.items() if k not in ('key', 'owner')},
                  'owner:', owner_status(entry.get('owner')) if entry else 'free')
            if entry and not pids and not entry.get('owner'):
                print('  Reserved without Editor. Only if the agent has stopped, run:',
                      'python scripts/unity_pool.py recover', entry['branch'])
        return True
    if args.action == 'take':
        return acquire(state, args)
    if args.action == 'recover':
        n = next((i for i,v in state.items() if v['branch'] == args.branch), None)
        require(n, 'Unknown branch')
    else:
        n = next((i for i,v in state.items() if v['key'] == args.key), None)
        require(n, 'Unknown lease')
    root = checkout(n)
    entry = state[n]
    verify(n)
    require(git(root, 'branch', '--show-current') == entry['branch'], 'Unexpected branch')
    if args.action == 'reserve':
        files = {asset(n,f).lower().removesuffix('.meta') for f in args.files}
        for other, v in state.items():
            overlap = files.intersection(v['files'])
            require(other == n or not overlap, f'Already reserved by {other}: {overlap}')
        entry['files'] = sorted(files.union(entry['files']))
    elif args.action == 'open':
        # Main may have reopened after take, even while all three leases exist.
        offline(n)
        limit, main = capacity()
        others = [p for i in SLOTS if i != n for p in editors(project(i))]
        if len(others) >= limit:
            args.wait_for = main + others
            return False
        launch(n, entry, args.focus)
    elif args.action == 'review':
        require(not git(root, 'diff', '--cached', '--name-only'), 'Commit staged changes first')
        # A running editor can have temporary package overrides until tidy.
        pending = git(root, 'status', '--short')
        if pending:
            print('Verify these are temporary or unrelated before review:', pending, sep='\n')
        if not args.text:
            focus_editor(n)
        entry['phase'] = 'review'
        entry['review_head'] = git(root, 'rev-parse', 'HEAD')
        print(entry['branch'], entry['review_head'][:10])
    elif args.action == 'focus':
        focus_editor(n)
        return True
    elif args.action == 'close':
        for proc in editors(project(n)):
            # Normal WM_CLOSE allows Unity to ask about unsaved changes.
            sp.run(['powershell.exe','-NoProfile','-Command',
                    f'if (!(Get-Process -Id {proc.pid}).CloseMainWindow()) {{exit 1}}'], check=True)
    elif args.action == 'integrate':
        recover_stopped(state, skip=n)
        if any(v.get('integrating') for i,v in state.items() if i != n):
            return False
        clean(n)
        entry['integrating'] = True
        save(state)
        git(root, 'fetch', CFG['remote'])
        base = CFG['remote'] + '/' + CFG['base']
        print('Base:', git(root, 'rev-parse', base))
        print(git(root, 'merge', '--no-edit', base))
        print('Recheck and review before any push or PR.')
    elif args.action == 'unlock':
        entry.pop('integrating', None)
    elif args.action == 'tidy':
        clean(n)
    elif args.action == 'recover':
        require(owner_status(entry.get('owner')) != 'active', 'Agent still active')
        park(state, n)
        return True
    elif args.action == 'release':
        clean(n)
        git(root, 'switch', '--detach', 'HEAD')
        del state[n]
    save(state, args.action in ('release', 'unlock'))
    return True


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest='action', required=True)
    sub.add_parser('status')
    sub.add_parser('memory')
    recover = sub.add_parser('recover', help='Park an interrupted task after confirming its owner stopped')
    recover.add_argument('branch', help='Exact branch from status, including codex/')
    take = sub.add_parser('take')
    take.add_argument('task')
    take.add_argument('--start', default='HEAD')
    take.add_argument('--resume', action='store_true')
    for action in ('reserve','open','close','review','focus','integrate','unlock','tidy','release'):
        cmd = sub.add_parser(action)
        cmd.add_argument('key')
        if action == 'review':
            cmd.add_argument('--text', action='store_true')
        if action == 'reserve':
            cmd.add_argument('files', nargs='+')
        if action == 'open':
            cmd.add_argument('focus', nargs='?')
    args = parser.parse_args()
    require(re.fullmatch('[a-zA-Z0-9_-]+', CFG['prefix']), 'Invalid slot prefix')
    if args.action == 'take':
        args.start = git(MAIN, 'rev-parse', '--verify', '--end-of-options', args.start+'^{commit}')
    if args.action == 'memory':
        return memory()
    waiting = False
    while True:
        with locked() as state:
            if perform(state, args):
                return
            # Codex task completion does not signal our Windows event.
            watch = args.action in ('take', 'integrate') and any(
                v.get('owner') for v in state.values())
            event = change_event()
        try:
            if not waiting:
                print('Waiting for release...', flush=True)
                waiting = True
            wait_for_change(event, getattr(args, 'wait_for', []),
                            15000 if watch else _winapi.INFINITE)
        finally:
            _winapi.CloseHandle(event)


if __name__ == '__main__':
    main()
