from pathlib import Path
import tempfile
import subprocess
import sys
import time
import unittest
from unittest.mock import Mock, patch

import unity_dialog as pool


class DialogTests(unittest.TestCase):
    def test_skip_inaccessible_editor(self):
        project = Path.cwd()
        denied, accessible = [Mock(info={'name': 'Unity.exe'}) for _ in range(2)]
        denied.cmdline.side_effect = pool.psutil.AccessDenied(123)
        accessible.cmdline.return_value = ['Unity.exe', '-projectPath', str(project)]
        with patch.object(pool.psutil, 'process_iter', return_value=[denied, accessible]):
            self.assertEqual(list(pool.editors(project)), [accessible])

    def test_scope(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(pool, 'git') as git, \
                patch.object(pool, 'editors') as editors, patch.object(Path, 'home', return_value=Path(tmp)):
            common = Path(tmp).resolve()
            main = common / 'repo'
            root = common / '.codex/worktrees/paws-agent-1/repo'
            project = root / 'Paws-Parcels'
            project.mkdir(parents=True)
            (common / 'unity-pool.json').write_text('{"1":{"branch":"codex/test","key":"valid"}}')
            def resolve(key, checkout=root):
                git.side_effect = [str(checkout), str(common), f'worktree {main}', str(common), 'codex/test']
                return pool.agent_editor(project, key)
            with self.assertRaises(SystemExit):
                resolve('valid', main)
            with self.assertRaises(SystemExit):
                resolve('invalid')
            editors.assert_not_called()
            for editors.return_value in ([], [object(), object()]):
                with self.assertRaises(SystemExit):
                    resolve('valid')
            editors.return_value = [object()]
            self.assertIs(resolve('valid'), editors.return_value[0])
            editors.assert_called_with(project)

    def test_empty(self):
        self.assertEqual(pool.dialog(pool.psutil.Process(), None), [])

    @unittest.skipUnless('--desktop' in sys.argv, 'requires interactive Windows desktop')
    def test_native_dialog(self):
        # A second prompt in the same process must reject the first prompt's ID.
        script = """
import ctypes
box = ctypes.windll.user32.MessageBoxW
for question in ('Keep settings?', 'Keep files?'):
    if box(None, question, 'Pool test', 4) != 7:
        raise SystemExit(1)
"""
        with subprocess.Popen([sys.executable, '-c', script]) as child:
            try:
                proc = pool.psutil.Process(child.pid)
                for i, question in enumerate(('Keep settings?', 'Keep files?')):
                    deadline = time.monotonic() + 10
                    while time.monotonic() < deadline:
                        dialogs = pool.dialog(proc, None)
                        if dialogs and dialogs[0]['text'] == [question]:
                            break
                    else:
                        self.fail(f'Test dialog did not appear {dialogs} {child.poll()}')
                    current, = dialogs
                    no, = [b['name'] for b in current['buttons'] if b['control'] == '7']
                    error = 'Dialog missing or changed' if i else 'Expected one enabled button'
                    with self.assertRaisesRegex(SystemExit, error):
                        pool.dialog(proc, click if i else [current['id'], 'Missing button'])
                    click = [current['id'], no]
                    self.assertEqual(pool.dialog(proc, click)['invoked'], no)
                self.assertEqual(child.wait(timeout=3), 0)
            finally:
                if child.poll() is None:
                    child.terminate()

if __name__ == '__main__':
    unittest.main(argv=[a for a in sys.argv if a != '--desktop'])
