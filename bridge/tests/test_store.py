import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from app import config, store

BRIDGE_ROOT = Path(__file__).resolve().parents[1]

WORKER = """
import sys
sys.path.insert(0, sys.argv[1])
from app import store
for i in range(20):
    store.create_job({'id': f'{sys.argv[2]}_{i:02d}', 'status': 'queued'})
"""


class StoreTests(unittest.TestCase):
    def test_concurrent_processes_do_not_lose_jobs(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            with patch.object(config, 'DATA_DIR', root), \
                 patch.object(config, 'JOBS_FILE', root / 'jobs.json'), \
                 patch.object(config, 'ASSETS_FILE', root / 'assets.json'):
                env = dict(os.environ, MUSE_STUDIO_DATA_DIR=str(root))
                procs = [
                    subprocess.Popen(
                        [sys.executable, '-c', WORKER, str(BRIDGE_ROOT), f'p{n}'],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env,
                    )
                    for n in range(3)
                ]
                for proc in procs:
                    _, err = proc.communicate(timeout=30)
                    self.assertEqual(proc.returncode, 0, err.decode('utf-8', errors='replace'))
                jobs = store.list_jobs()
                self.assertEqual(len(jobs), 60)
                self.assertEqual(len({j['id'] for j in jobs}), 60)


if __name__ == '__main__':
    unittest.main()
