"""List or invoke native dialogs in an isolated Unity worktree on Windows."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess as sp

import psutil

HERE = Path(__file__).resolve().parent


def git(root, *args):
    return sp.check_output(['git', '-C', root, *args], encoding='utf8').strip()


def require(ok, message):
    if not ok:
        raise SystemExit(message)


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


def dialog(proc, click):
    request = dict(pid=proc.pid, started=str(round(proc.create_time() * 1000)))
    if click:
        token, button = click
        require(re.fullmatch('[0-9a-fA-F]{20}', token) and button.strip(), 'Expected dialog ID and button name')
        request.update(id=token, button=button)
    try:
        result = sp.run(['pwsh.exe', '-NoProfile', '-NonInteractive', '-File',
                         HERE/'unity-dialog.ps1'], env=dict(os.environ, UNITY_POOL_DIALOG=json.dumps(request)),
                        capture_output=True, encoding='utf8', timeout=10)
    except FileNotFoundError:
        raise SystemExit('Install PowerShell 7 (pwsh.exe) for dialog control.')
    except sp.TimeoutExpired:
        raise SystemExit('Dialog inspection or click timed out. List again before retrying.')
    require(result.returncode == 0, result.stderr.strip() or 'Dialog operation failed. List again before retrying.')
    return json.loads(result.stdout)


def agent_editor(project, key):
    project = project.resolve(strict=True)
    root = Path(git(project, 'rev-parse', '--show-toplevel')).resolve()
    common = Path(git(HERE, 'rev-parse', '--path-format=absolute', '--git-common-dir'))
    main = Path(git(HERE, 'worktree', 'list', '--porcelain').splitlines()[0][9:]).resolve()
    require(root != main and project == root / 'Paws-Parcels', 'Expected a separate Unity worktree')
    require(Path(git(root, 'rev-parse', '--path-format=absolute', '--git-common-dir')) == common,
            'Different repository')
    branch = git(root, 'branch', '--show-current')
    require(branch.startswith('codex/'), 'Expected an agent branch')
    state = common / 'unity-pool.json'
    if state.exists():
        leases = json.loads(state.read_text())
        slot = next((n for n, v in leases.items() if key and v['key'] == key), None)
        lease = leases.get(slot)
        require(lease and lease['branch'] == branch, 'Missing or incorrect lease key')
        expected = Path.home() / '.codex/worktrees' / f'paws-agent-{slot}' / main.name
        require(root == expected.resolve(), 'Worktree does not match lease')
    else:
        require(not key, 'Cannot verify lease without pool state')
    processes = list(editors(project))
    require(len(processes) == 1, 'Expected one running Editor in this worktree')
    return processes[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project-path', type=Path, required=True)
    parser.add_argument('--key', help='Required when the Unity pool manages the repository')
    parser.add_argument('--click', nargs=2, metavar=('ID', 'BUTTON'))
    args = parser.parse_args()
    proc = agent_editor(args.project_path, args.key)
    print(json.dumps(dialog(proc, args.click), indent=2))


if __name__ == '__main__':
    main()
