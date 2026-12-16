"""Focused standard-library handoff contract tests."""
import unittest
from check_handoff import validate

BASE = "a" * 40
GOOD = f"""# Current handover
Sequence: 2
Status: READY
Owner: CODEX
Packet: [P002](packets/P002.md)
Base: {BASE}
Evidence: [review](../logs/report.md)
Summary: Prior check accepted.
Next: Execute one test.
Handoff: 2026-12-15T12:00:00+02:00 | CHATGPT -> CODEX
"""


class ContractTests(unittest.TestCase):
    def check(self, text=GOOD, **kwargs):
        return validate(text, handover_path="docs/CONTINUATION.md",
                        exists=lambda p: p in {"docs/packets/P002.md", "logs/report.md"},
                        **kwargs)

    def test_valid(self):
        self.assertEqual(self.check(previous=GOOD.replace("Sequence: 2", "Sequence: 1"),
                                    expected_base=BASE), [])

    def test_reject_stale_sequence_and_parent(self):
        self.assertTrue(self.check(previous=GOOD))
        self.assertTrue(self.check(expected_base="b"*40))

    def test_reject_owner_timestamp_and_link(self):
        for bad in (GOOD.replace("Owner: CODEX", "Owner: CHATGPT"),
                    GOOD.replace("+02:00", "+03:00"),
                    GOOD.replace("packets/P002.md", "../../escape.md"),
                    GOOD.replace("packets/P002.md", "missing.md")):
            self.assertTrue(self.check(bad))

    def test_reject_word_and_byte_limits(self):
        self.assertTrue(self.check(GOOD.replace("Prior check accepted.", "x "*101)))
        self.assertTrue(self.check(GOOD.replace("Prior check accepted.", "é"*1100)))

    def test_terminal_and_idle(self):
        terminal = GOOD.replace("READY", "BLOCKED").replace("Owner: CODEX", "Owner: CHATGPT").replace(
            "CHATGPT -> CODEX", "CODEX -> CHATGPT")
        self.assertEqual(self.check(terminal), [])
        idle = GOOD.replace("READY", "IDLE").replace("Owner: CODEX", "Owner: USER").replace(
            "[P002](packets/P002.md)", "NONE").replace("CHATGPT -> CODEX", "CHATGPT -> USER")
        self.assertEqual(self.check(idle), [])


if __name__ == "__main__":
    unittest.main()
