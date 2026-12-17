"""Focused compact Error Finder presentation regression; no operational data."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

SCRIPT = Path(__file__).with_name("error_finder.py")
spec = importlib.util.spec_from_file_location("error_finder", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)
NOW = "2026-12-16 16:40:00 UTC"

def item(signature, last=NOW, count=2, severity="ERROR"):
    return {"signature":signature,"last_seen":last,"severity":severity,
            "occurrences":count,"source_counts":{"jobs/a.log":count}}

class CompactReportTests(unittest.TestCase):
    def test_cron_prefixed_traceback_keeps_exception(self):
        lines = [
            "2026-12-17T14:41:05Z [CRON_OUTPUT] Traceback (most recent call last):",
            "2026-12-17T14:41:05Z [CRON_OUTPUT]   File \"task.py\", line 3, in main",
            "2026-12-17T14:41:05Z [CRON_OUTPUT]     calibrate()",
            "2026-12-17T14:41:05Z [CRON_OUTPUT] ValueError: disconnected strip groups",
            "2026-12-17T14:41:06Z [CRON_RUN] status=ok exit_code=0",
        ]
        traces = mod.extract_tracebacks(lines)
        self.assertEqual(len(traces), 1)
        self.assertIn("ValueError: disconnected strip groups", traces[0])
        self.assertNotIn("[CRON_RUN]", traces[0])

    def test_group_variants_and_retain_catalog(self):
        issues={"a":item("Warning: acquisition mi0126350001757 failed"),
                "b":item("Warning: acquisition mi0126350001758 failed", count=3)}
        original=repr(issues)
        result=mod.compact_report(issues,{}, {},NOW)
        self.assertIn("5 observations / 2 signatures",result)
        self.assertEqual(repr(issues),original)
        self.assertNotIn("mi0126350001757",result)

    def test_old_issues_and_wrapper_duplicates_not_current(self):
        issues={"a":item("old fault","2026-12-10 10:00:00 UTC"),
                "b":item("[CRON_RUN] status=failed"),
                "c":item("real failure")}
        result=mod.compact_report(issues,{}, {},NOW)
        self.assertNotIn("old fault",result)
        self.assertNotIn("[CRON_RUN] status=failed",result)
        self.assertIn("real failure",result)
        self.assertIn("3 issue signatures",result)

    def test_status_and_historical_traceback(self):
        traces={"a":{"first_seen":"2026-12-14 08:00:00 UTC","source_log":"sim.log",
                    "traceback":"Traceback (most recent call last):\nValueError: selected mesh row has param_set_id=5737"},
                "b":{"first_seen":"2026-12-14 09:00:00 UTC","source_log":"sim.log",
                    "traceback":"Traceback (most recent call last):\nValueError: selected mesh row has param_set_id=5738"}}
        result=mod.compact_report({},traces,{"a.csv":"2026-12-16T10:00:00Z|failed|1",
                                           "b.csv":"2026-12-16T10:01:00Z|success|0"},NOW)
        self.assertIn("a.csv | exit 1",result)
        self.assertNotIn("b.csv",result)
        self.assertIn("Historical traceback families: 1",result)
        self.assertIn("2 signatures",result)

    def test_bounded_output_and_sensitive_text(self):
        issues={str(i):item("failure variant "+chr(65+i%26)+chr(65+i//26)+"x"*1000) for i in range(100)}
        issues["secret"]=item("password=private-value")
        result=mod.compact_report(issues,{}, {},NOW,limit=3)
        self.assertIn("showing 3",result)
        self.assertNotIn("private-value",result)
        self.assertLess(len(result.encode()),5000)

    def test_atomic_replacement(self):
        with tempfile.TemporaryDirectory() as tmp:
            path=Path(tmp)/"summary.txt"
            path.write_text("old")
            expected=mod.write_compact_report(path,{}, {},{},NOW)
            self.assertEqual(path.read_text(),expected)
            self.assertEqual(list(Path(tmp).iterdir()),[path])

if __name__=="__main__":
    unittest.main()
