"""Safe tests for the dispatcher. No live Editor, repository writes or remote calls."""
import argparse
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

import unity_pool as pool


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        generation = pool.mmap.mmap(-1, 16)
        self.addCleanup(generation.close)
        mock = patch.multiple(pool, SCOPE='Local\\test-' + pool.secrets.token_hex(12),
                              generation=generation, STATE=root/'pool.json', checkout=lambda n: root/str(n),
                              verify=lambda n: None, git=lambda *a: 'codex/one')
        mock.start()
        self.addCleanup(mock.stop)
        self.state = {str(i):dict(key=str(i), files=[], branch='codex/'+name)
                      for i,name in enumerate(('one','two'),1)}

    def perform(self, action, **args):
        return pool.perform(self.state, argparse.Namespace(action=action, key='1', **args))

    def test_skip_inaccessible_editor(self):
        project = Path.cwd()
        denied, accessible = [Mock(info={'name': 'Unity.exe'}) for _ in range(2)]
        denied.cmdline.side_effect = pool.psutil.AccessDenied(123)
        accessible.cmdline.return_value = ['Unity.exe', '-projectPath', str(project)]
        with patch.object(pool.psutil, 'process_iter', return_value=[denied, accessible]):
            self.assertEqual(list(pool.editors(project)), [accessible])

    @patch.object(pool, 'editors', return_value=[object()])
    def test_main_open(self, _):
        self.assertFalse(self.perform('take', task='three'))

    @patch.object(pool, 'editors', return_value=[])
    @patch.object(pool, 'clean')
    def test_main_closed(self, *_):
        pool.checkout('3').mkdir()
        with patch.object(pool, 'git', return_value=''), patch.object(pool, 'save'), patch('builtins.print'):
            self.assertTrue(self.perform('take', task='three', start='HEAD', resume=False))
            self.assertEqual(self.state['3']['branch'], 'codex/three')
            self.assertFalse(self.perform('take', task='four'))

    @patch.object(pool, 'editors', return_value=[])
    def test_recover_interrupted_task(self, _):
        root = pool.checkout('1')
        root.mkdir()
        (root/'unfinished').write_text('keep')
        self.state['3'] = dict(key='3', branch='codex/three', files=[])
        self.assertFalse(self.perform('take', task='four'))
        def git(path, *args):
            if args[:2] == ('worktree', 'move'):
                Path(args[2]).rename(args[3])
            else:
                return 'codex/one'
        with patch.object(pool, 'git', git), patch.object(pool, 'save') as save, patch('builtins.print'):
            self.assertTrue(self.perform('recover', branch='codex/one'))
            save.assert_called_once_with(self.state, True)
            self.assertNotIn('1', self.state)
            self.assertEqual(next(root.parent.rglob('unfinished')).read_text(), 'keep')
            self.assertFalse(root.exists())
            with patch.object(pool, 'git', return_value=''), patch.object(pool, 'clean'):
                self.assertTrue(self.perform('take', task='four', start='HEAD', resume=False))

    def test_recover_guards(self):
        with patch.object(pool, 'editors', return_value=[object()]):
            with self.assertRaisesRegex(SystemExit, 'Editor open'):
                self.perform('recover', branch='codex/one')
        with patch.object(pool, 'editors', return_value=[]):
            lock = pool.project('1')/'Temp/UnityLockfile'
            lock.parent.mkdir(parents=True)
            lock.touch()
            with self.assertRaisesRegex(SystemExit, 'UnityLockfile'):
                self.perform('recover', branch='codex/one')
            with self.assertRaisesRegex(SystemExit, 'Unexpected branch'):
                self.perform('recover', branch='codex/two')
            with self.assertRaisesRegex(SystemExit, 'Unknown branch'):
                self.perform('recover', branch='codex/other')
        self.assertEqual(len(self.state), 2)

    def owner(self):
        log = Path(self.temp.name)/'session.jsonl'
        log.touch()
        host = pool.psutil.Process()
        owner = dict(thread='test', log=str(log), offset=0,
                     pid=host.pid, started=host.create_time())
        self.state['1']['owner'] = owner
        return owner, log

    def event(self, log, kind):
        with log.open('a') as stream:
            stream.write(pool.json.dumps(dict(type='event_msg', payload=dict(type=kind)))+'\n')

    def test_owner_lifecycle(self):
        owner, log = self.owner()
        self.event(log, 'task_complete')
        owner['offset'] = log.stat().st_size
        self.assertEqual(pool.owner_status(owner), 'active')
        self.event(log, 'turn_aborted')
        self.assertEqual(pool.owner_status(owner), 'stopped')
        self.event(log, 'task_started')
        self.assertEqual(pool.owner_status(owner), 'active')
        self.event(log, 'task_complete')
        self.assertEqual(pool.owner_status(owner), 'stopped')
        log.unlink()
        self.assertEqual(pool.owner_status(owner), 'unknown')

    def test_host_exit_and_pid_reuse(self):
        owner, log = self.owner()
        owner['started'] -= 1
        self.assertEqual(pool.owner_status(owner), 'stopped')
        with patch.object(pool.psutil, 'Process', side_effect=pool.psutil.NoSuchProcess(1)):
            self.assertEqual(pool.owner_status(owner), 'stopped')
        log.write_text('{"type":')
        self.assertEqual(pool.owner_status(owner), 'unknown')

    @patch.object(pool, 'editors', return_value=[])
    def test_protected(self, editors):
        owner, log = self.owner()
        with patch.object(pool, 'park') as park:
            pool.recover_stopped(self.state)
            with self.assertRaisesRegex(SystemExit, 'Agent still active'):
                self.perform('recover', branch='codex/one')
            self.event(log, 'task_complete')
            editors.return_value = [object()]
            pool.recover_stopped(self.state)
            editors.return_value = []
            self.state['1']['phase'] = 'review'
            pool.recover_stopped(self.state)
            self.state['1']['phase'] = 'work'
            with patch.dict(pool.os.environ, CODEX_THREAD_ID='test'):
                pool.recover_stopped(self.state)
            park.assert_not_called()

    @patch.object(pool, 'editors', return_value=[])
    def test_auto_before_capacity(self, _):
        owner, log = self.owner()
        self.state['3'] = dict(branch='codex/three', key='3')
        args = argparse.Namespace(task='next', start='HEAD', resume=False)
        self.assertFalse(pool.acquire(self.state, args))
        self.event(log, 'turn_aborted')
        root = pool.checkout('1')
        root.mkdir()
        (root/'unfinished').write_text('keep')
        def git(path, *args):
            if args[:2] == ('worktree', 'move'):
                Path(args[2]).rename(args[3])
            elif args[:2] == ('worktree', 'add'):
                root.mkdir()
            elif path == root and (root/'unfinished').exists():
                return 'codex/one'
            return ''
        with patch.object(pool, 'git', git), patch.object(pool, 'save'), \
                patch.object(pool, 'clean'), patch('builtins.print'):
            self.assertTrue(pool.acquire(self.state, args))
            self.assertEqual(self.state['1']['branch'], 'codex/next')
            self.assertEqual(next(root.parent.glob('saved-*/unfinished')).read_text(), 'keep')

    def test_main_reopened(self):
        self.state['3'] = dict(key='3', files=[], branch='codex/three')
        with patch.object(pool, 'offline'), patch.object(pool, 'editors', return_value=[object()]), \
                patch.object(pool, 'launch') as launch:
            self.assertFalse(self.perform('open', focus=None))
            launch.assert_not_called()

    def test_wakes_when_process_exits(self):
        event = pool.K.CreateEventW(None, True, False, None)
        with subprocess.Popen(
                [sys.executable, '-c', 'import time; time.sleep(.25)']) as child:
            timer = threading.Timer(3, pool.K.SetEvent, [event])
            timer.start()
            try:
                pool.wait_for_change(event, [pool.psutil.Process(child.pid)])
                self.assertIsNotNone(child.poll())
                self.assertEqual(pool.K.WaitForSingleObject(event, 0), 258)
            finally:
                timer.cancel()
                pool._winapi.CloseHandle(event)

    def test_lock(self):
        self.state['2']['files'] = ['assets/hero.prefab']
        with self.assertRaises(SystemExit):
            self.perform('reserve', files=['Assets/Hero.prefab.meta'])
        self.perform('reserve', files=['Assets/UI.prefab'])
        self.assertEqual(self.state['1']['files'], ['assets/ui.prefab'])

    def test_escape(self):
        with self.assertRaises(SystemExit):
            self.perform('reserve', files=['../file'])

    def test_integration(self):
        self.state['2']['integrating'] = True
        self.assertFalse(self.perform('integrate'))

    def test_owner(self):
        with self.assertRaises(SystemExit):
            pool.perform(self.state, argparse.Namespace(action='close', key='bad'))

    @patch.object(pool, 'focus_editor')
    def test_review_focus(self, focus):
        with patch.object(pool, 'git', side_effect=['codex/one', '', '', 'abc123']):
            self.perform('review', text=False)
        focus.assert_called_once_with('1')
        self.assertEqual(self.state['1']['phase'], 'review')

    def test_review_staged(self):
        with self.assertRaisesRegex(SystemExit, 'Commit staged'):
            self.perform('review', text=True)

    def test_event(self):
        first = pool.change_event()
        self.addCleanup(pool._winapi.CloseHandle, first)
        second = pool.change_event()
        self.addCleanup(pool._winapi.CloseHandle, second)
        with patch.object(pool, 'git', side_effect=['codex/one', '', '', 'abc123']):
            self.perform('review', text=True)
        self.assertEqual(self.state['1']['review_head'], 'abc123')
        self.assertEqual(pool.K.WaitForSingleObject(first, 0), 258)
        self.perform('unlock')

        # Another command starts waiting before either older waiter runs.
        later = pool.change_event()
        self.addCleanup(pool._winapi.CloseHandle, later)
        self.assertEqual(pool.K.WaitForSingleObject(later, 0), 258)
        self.assertEqual(pool.K.WaitForSingleObject(first, 0), 0)
        self.assertEqual(pool.K.WaitForSingleObject(second, 0), 0)
        pool.save(self.state, wake=True)
        self.assertEqual(pool.K.WaitForSingleObject(later, 0), 0)


if __name__ == '__main__':
    unittest.main()
