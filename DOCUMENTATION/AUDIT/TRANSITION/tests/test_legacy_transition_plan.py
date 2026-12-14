import hashlib
import fcntl
from pathlib import Path
import subprocess
import tempfile
import unittest
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from legacy_transition_plan import ALIASES, STAGE, WRAPPER, LOGGER, SNAPSHOT, job_lines, render_candidate, verify_runtime, reviewed_manifest


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name).resolve()
        self.production = self.root / 'production'
        self.legacy = self.root / 'legacy'
        self.production.mkdir(); self.legacy.mkdir()
        git(self.legacy, 'init', '-q')
        git(self.legacy, 'config', 'user.email', 'test@example.invalid')
        git(self.legacy, 'config', 'user.name', 'Fixture')
        for path in [WRAPPER, f'{STAGE}/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh']:
            f = self.legacy / path
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text('#!/bin/bash\nexit 0\n')
        git(self.legacy, 'add', '.'); git(self.legacy, 'commit', '-qm', 'Fixture source')
        self.rev = git(self.legacy, 'rev-parse', 'HEAD')
        git(self.legacy, 'switch', '--detach', self.rev)
        for rel in ALIASES:
            p, q = self.production / rel, self.legacy / rel
            p.mkdir(parents=True, exist_ok=True); q.parent.mkdir(parents=True, exist_ok=True)
            q.symlink_to(p, target_is_directory=True)
        self.original = (f'# existing\nDATAFLOW_ROOT={self.production}\n'
                         f'* * * * * /bin/bash {self.production}/{WRAPPER} -- /usr/bin/flock -n $DATAFLOW_ROOT/lock /bin/bash $MASTER_STAGE_ROOT/guide_raw_to_corrected.sh -s 1\n'
                         f'@hourly /bin/bash {self.production}/{WRAPPER} -- $PYTHON_BIN $DATAFLOW_ROOT/source_admin.py\n'
                         '0 * * * * unrelated --argument\n').encode()
        self.manifest = {'crontab_sha256': hashlib.sha256(self.original).hexdigest(),
                         'jobs': {str(n): {'command_sha256': hashlib.sha256(c.encode()).hexdigest(), 'action': a}
                                  for (n, _, c), a in zip(job_lines(self.original.decode()), ['legacy', 'canonical', 'hold'])}}

    def test_exact_detached_source_and_aliases(self):
        report = verify_runtime(self.production, self.legacy, self.rev)
        self.assertEqual(report['legacy_revision'], self.rev)
        self.assertEqual(len(report['aliases']), len(ALIASES))

    def test_changed_source_rejected(self):
        (self.legacy / WRAPPER).write_text('changed')
        with self.assertRaisesRegex(ValueError, 'tracked changes'):
            verify_runtime(self.production, self.legacy, self.rev)

    def test_wrong_alias_rejected(self):
        link = self.legacy / ALIASES[1]
        link.unlink(); link.symlink_to(self.production / ALIASES[0])
        with self.assertRaisesRegex(ValueError, 'Shared directory differs'):
            verify_runtime(self.production, self.legacy, self.rev)

    def test_shared_runtime_lock_is_same_inode(self):
        rel = ALIASES[3] + '/example.lock'
        with (self.production / rel).open('a+') as a, (self.legacy / rel).open('a+') as b:
            self.assertTrue((self.production / rel).samefile(self.legacy / rel))
            fcntl.flock(a, fcntl.LOCK_EX | fcntl.LOCK_NB)
            with self.assertRaises(BlockingIOError):
                fcntl.flock(b, fcntl.LOCK_EX | fcntl.LOCK_NB)

    def test_untracked_shadow_rejected(self):
        (self.legacy / 'shadow.py').write_text('pass')
        with self.assertRaisesRegex(ValueError, 'Unexpected local files'):
            verify_runtime(self.production, self.legacy, self.rev)

    def test_hidden_index_flag_rejected(self):
        git(self.legacy, 'update-index', '--assume-unchanged', WRAPPER)
        with self.assertRaisesRegex(ValueError, 'Hidden index flags'):
            verify_runtime(self.production, self.legacy, self.rev)

    def test_wrong_revision_rejected(self):
        with self.assertRaisesRegex(ValueError, 'revision'):
            verify_runtime(self.production, self.legacy, 'a'*40)

    def test_render_preserves_environment_and_other_jobs(self):
        result = render_candidate(self.original, self.manifest, self.production, self.legacy).decode()
        self.assertIn(f'DATAFLOW_ROOT={self.production}\n', result)
        self.assertIn(f'/bin/bash {self.legacy}/{WRAPPER} -- /usr/bin/flock -n {self.legacy}/lock /bin/bash {self.legacy}/{STAGE}/guide_raw_to_corrected.sh -s 1', result)
        self.assertIn(f'@hourly /bin/bash {self.production}/{WRAPPER} -- $PYTHON_BIN $DATAFLOW_ROOT/source_admin.py', result)
        self.assertIn('# MINGO TRANSITION HOLD 0 * * * * unrelated --argument', result)

    def _render_one(self, command):
        raw = ("* * * * * " + command + "\n").encode()
        plan = {"crontab_sha256": hashlib.sha256(raw).hexdigest(),
                "jobs": {"1": {"command_sha256": hashlib.sha256(command.encode()).hexdigest(), "action": "legacy"}}}
        return render_candidate(raw, plan, self.production, self.legacy).decode()

    def test_direct_logged_legacy_guide(self):
        command = (f"/bin/bash $DATAFLOW_ROOT/{LOGGER} "
                   "$DATAFLOW_ROOT/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/CRON_LOGS/guide.log -- "
                   "/usr/bin/flock -n $DATAFLOW_ROOT/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/LOCKS/cron/guide.lock "
                   "/bin/bash $MASTER_STAGE_ROOT/STAGE_1/EVENT_DATA/guide_raw_to_corrected.sh -s 1")
        result = self._render_one(command)
        self.assertIn(f"DATAFLOW_ROOT={self.legacy}", result)
        self.assertIn("-u PYTHONPATH -u PYTHONHOME -u DATAFLOW_PATHS_CONFIG", result)
        self.assertIn(f"/bin/bash {self.legacy}/{LOGGER}", result)
        self.assertIn(f"/usr/bin/flock -n {self.legacy}/CONTEXTUAL/OPERATIONS/OPERATIONS_RUNTIME/LOCKS/cron/guide.lock", result)
        self.assertNotIn(str(self.production), result)
        self.assertNotIn(WRAPPER, result)

    def test_direct_logged_resource_gate_preserved(self):
        command = (f"/bin/bash $DATAFLOW_ROOT/{LOGGER} $DATAFLOW_ROOT/runtime.log -- "
                   "/bin/bash $DATAFLOW_ROOT/resource_gate.sh --tag reprocessing -- "
                   "/usr/bin/flock -n $DATAFLOW_ROOT/test.lock $PYTHON_BIN -u $MASTER_STAGE_ROOT/reprocess.py 1")
        result = self._render_one(command)
        self.assertIn(f"/bin/bash {self.legacy}/resource_gate.sh --tag reprocessing -- /usr/bin/flock -n {self.legacy}/test.lock {self.legacy}/.venv/bin/python3 -u {self.legacy}/{STAGE}/reprocess.py 1", result)

    def test_rendered_logger_receives_pinned_environment(self):
        import os
        import json
        logger = self.legacy / LOGGER
        logger.parent.mkdir(parents=True, exist_ok=True)
        logger.write_text('#!/bin/bash\nexec /usr/bin/python3 -c \'import os,json,sys; print(json.dumps({"root":os.environ.get("DATAFLOW_ROOT"),"pythonpath":os.environ.get("PYTHONPATH"),"paths_config":os.environ.get("DATAFLOW_PATHS_CONFIG"),"args":sys.argv[1:]}))\' "$@"\n')
        command = (f"/bin/bash $DATAFLOW_ROOT/{LOGGER} $DATAFLOW_ROOT/log -- "
                   "$PYTHON_BIN $MASTER_STAGE_ROOT/task.py 1")
        rendered = self._render_one(command).split(None, 5)[5]
        env = dict(os.environ, DATAFLOW_ROOT=str(self.production),
                   PYTHONPATH=str(self.production), DATAFLOW_PATHS_CONFIG="wrong.yaml")
        result = json.loads(subprocess.check_output(["/bin/bash", "-c", rendered], env=env, text=True))
        self.assertEqual(result["root"], str(self.legacy))
        self.assertIsNone(result["pythonpath"])
        self.assertIsNone(result["paths_config"])
        self.assertEqual(result["args"], [f"{self.legacy}/log", "--", f"{self.legacy}/.venv/bin/python3", f"{self.legacy}/{STAGE}/task.py", "1"])

    def test_snapshot_group_requires_review(self):
        with self.assertRaisesRegex(ValueError, "Snapshot group"):
            self._render_one(f"/bin/bash $DATAFLOW_ROOT/{LOGGER} $DATAFLOW_ROOT/log -- $PYTHON_BIN $DATAFLOW_ROOT/{SNAPSHOT}")

    def test_shell_control_rejected(self):
        with self.assertRaisesRegex(ValueError, "shell control"):
            self._render_one(f"/bin/bash {self.production}/{WRAPPER} -- $PYTHON_BIN $DATAFLOW_ROOT/test.py; echo unsafe")

    def test_hash_conflict_rejected(self):
        with self.assertRaisesRegex(ValueError, 'changed since review'):
            render_candidate(self.original+b'\n', self.manifest, self.production, self.legacy)

    def test_unclassified_job_rejected(self):
        self.manifest['jobs'].pop('5')
        with self.assertRaisesRegex(ValueError, 'Every active job'):
            render_candidate(self.original, self.manifest, self.production, self.legacy)

    def test_unmanaged_legacy_reroute_rejected(self):
        self.manifest['jobs']['5']['action'] = 'legacy'
        with self.assertRaisesRegex(ValueError, 'exact installed'):
            render_candidate(self.original, self.manifest, self.production, self.legacy)

    def test_single_quote_root_rejected(self):
        text = self.original.replace(b'$DATAFLOW_ROOT/lock', b"'$DATAFLOW_ROOT/lock'")
        self.manifest['crontab_sha256'] = hashlib.sha256(text).hexdigest()
        n, _, c = job_lines(text.decode())[0]
        self.manifest['jobs'][str(n)]['command_sha256'] = hashlib.sha256(c.encode()).hexdigest()
        with self.assertRaisesRegex(ValueError, 'single quotes'):
            render_candidate(text, self.manifest, self.production, self.legacy)


    def test_explicit_legacy_snapshot_groups(self):
        command = f"/bin/bash $DATAFLOW_ROOT/{LOGGER} $DATAFLOW_ROOT/log -- $PYTHON_BIN -u $DATAFLOW_ROOT/{SNAPSHOT}"
        raw = ("0 * * * * " + command + "\n").encode()
        plan = {"crontab_sha256": hashlib.sha256(raw).hexdigest(),
                "jobs": {"1": {"command_sha256": hashlib.sha256(command.encode()).hexdigest(), "action": "legacy_snapshot"}}}
        rendered = render_candidate(raw, plan, self.production, self.legacy).decode()
        self.assertIn(f"{self.legacy}/{SNAPSHOT} --group task_scripts --group simulation_scripts", rendered)
        self.assertNotIn(str(self.production), rendered)

    def test_cron_percent_rejected(self):
        with self.assertRaisesRegex(ValueError, "shell control"):
            self._render_one(f"/bin/bash {self.production}/{WRAPPER} -- $PYTHON_BIN $DATAFLOW_ROOT/test.py %unsafe")

    def test_unknown_historical_schedule_rejected(self):
        with self.assertRaisesRegex(ValueError, "differs from reviewed"):
            reviewed_manifest(self.original)


if __name__ == '__main__':
    unittest.main()
