"""Safe tests for the dispatcher. No live Editor, repository writes or remote calls."""
import argparse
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
        mock = patch.multiple(pool, STATE=root/'pool.json', checkout=lambda n: root/n,
                              verify=lambda n: None, git=lambda *a: 'codex/one')
        mock.start()
        self.addCleanup(mock.stop)
        self.state = {str(i):dict(key=str(i), files=[], branch='codex/'+name)
                      for i,name in enumerate(('one','two'),1)}

    def perform(self, action, **args):
        return pool.perform(self.state, argparse.Namespace(action=action, key='1', **args))

    def test_limit(self):
        self.assertFalse(self.perform('take', task='three'))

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

    def test_event(self):
        # Use a private event. Do not disturb live agents.
        event = pool.K.CreateEventW(None, True, False, None)
        with patch.object(pool, 'changed', event):
            result = []
            t = threading.Thread(target=lambda: result.append(pool.K.WaitForSingleObject(event, 2000)))
            t.start()
            self.perform('review')
            self.assertEqual(pool.K.WaitForSingleObject(event, 0), 258)
            self.perform('unlock')
            t.join()
            self.assertEqual(result, [0])


if __name__ == '__main__':
    unittest.main()
