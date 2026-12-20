from pathlib import Path
import tempfile
import unittest

from .. import task_config_drafts as draft


class TaskConfigDraftTests(unittest.TestCase):
    def test_filter_draft_is_validated_and_does_not_change_active_config(self):
        with tempfile.TemporaryDirectory() as temp:
            principal = Path(temp) / "principal"
            path = draft.path_for("task_2_filters", principal=principal)
            path.parent.mkdir(parents=True)
            original = b"parameter,default,station_1\nlimit,10,\n"
            path.write_bytes(original)
            storage = Path(temp) / "drafts"
            source = draft.load("task_2_filters", principal=principal, drafts=storage)
            edited = "parameter,default,station_1\nlimit,12,\n"
            preview = draft.change("task_2_filters", source["source_sha256"], None, edited,
                                   principal=principal, drafts=storage)
            self.assertTrue(preview["changed"])
            self.assertFalse(storage.exists())
            saved = draft.change("task_2_filters", source["source_sha256"], None, edited,
                                 save=True, principal=principal, drafts=storage)
            self.assertTrue(saved["saved"])
            self.assertEqual(path.read_bytes(), original)
            self.assertEqual(draft.load("task_2_filters", principal=principal, drafts=storage)["draft_text"], edited)
            with self.assertRaisesRegex(ValueError, "Draft changed"):
                draft.change("task_2_filters", source["source_sha256"], None, edited,
                             save=True, principal=principal, drafts=storage)
            with self.assertRaisesRegex(ValueError, "Preserve CSV parameter rows"):
                draft.change("task_2_filters", source["source_sha256"], saved["draft_sha256"],
                             "parameter,default,station_1\nother,12,\n", principal=principal, drafts=storage)

    def test_yaml_top_level_shape(self):
        with tempfile.TemporaryDirectory() as temp:
            principal = Path(temp) / "principal"
            path = draft.path_for("task_2_settings", principal=principal)
            path.parent.mkdir(parents=True)
            path.write_text("create_plots: false\nlimit_number: null\n")
            source = draft.load("task_2_settings", principal=principal, drafts=Path(temp) / "drafts")
            with self.assertRaisesRegex(ValueError, "top-level"):
                draft.change("task_2_settings", source["source_sha256"], None,
                             "create_plots: true\n", principal=principal, drafts=Path(temp) / "drafts")


if __name__ == "__main__":
    unittest.main()
