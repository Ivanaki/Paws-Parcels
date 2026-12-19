"""Safe tests for the dispatcher. No live Editor, repository writes or remote calls."""
import argparse
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

import unity_pool as pool


class PoolTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        root = Path(self.temp.name)
        mock = patch.multiple(pool, STATE=root/'pool.json', checkout=lambda n: root/str(n),
                              verify=lambda n: None, git=lambda *a: 'codex/one')
        mock.start()
        self.addCleanup(mock.stop)
        self.state = {str(i):dict(key=str(i), files=[], branch='codex/'+name)
                      for i,name in enumerate(('one','two'),1)}

    def perform(self, action, **args):
        return pool.perform(self.state, argparse.Namespace(action=action, key='1', **args))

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

    def test_main_reopened(self):
        self.state['3'] = dict(key='3', files=[], branch='codex/three')
        with patch.object(pool, 'offline'), patch.object(pool, 'editors', return_value=[object()]), \
                patch.object(pool, 'launch') as launch:
            self.assertFalse(self.perform('open', focus=None))
            launch.assert_not_called()

    def test_wakes_when_process_exits(self):
        event = pool.K.CreateEventW(None, True, False, None)
        with patch.object(pool, 'changed', event), subprocess.Popen(
                [sys.executable, '-c', 'import time; time.sleep(.25)']) as child:
            timer = threading.Timer(3, pool.K.SetEvent, [event])
            timer.start()
            try:
                pool.wait_for_change([pool.psutil.Process(child.pid)])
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
        # Use a private event. Do not disturb live agents.
        event = pool.K.CreateEventW(None, True, False, None)
        with patch.object(pool, 'changed', event):
            result = []
            t = threading.Thread(target=lambda: result.append(pool.K.WaitForSingleObject(event, 2000)))
            t.start()
            with patch.object(pool, 'git', side_effect=['codex/one', '', '', 'abc123']):
                self.perform('review', text=True)
            self.assertEqual(self.state['1']['review_head'], 'abc123')
            self.assertEqual(pool.K.WaitForSingleObject(event, 0), 258)
            self.perform('unlock')
            t.join()
            self.assertEqual(result, [0])


if __name__ == '__main__':
    unittest.main()
