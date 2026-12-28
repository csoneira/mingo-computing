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

    def test_discovered_yaml_fields_keep_comments_and_save_only_draft(self):
        with tempfile.TemporaryDirectory() as temp:
            principal = Path(temp) / "principal"
            path = draft.path_for("task_2_settings", principal=principal)
            path.parent.mkdir(parents=True)
            original = "# keep this note\ncreate_plots: false # status\nlimits:\n  bounds: [1, 2]\n"
            path.write_text(original)
            storage = Path(temp) / "drafts"
            source = draft.load("task_2_settings", principal=principal, drafts=storage)
            self.assertEqual([f["path"] for f in source["fields"]],
                             [["create_plots"], ["limits", "bounds", 0], ["limits", "bounds", 1]])
            edits = [{"path": ["create_plots"], "value": True},
                     {"path": ["limits", "bounds", 1], "value": "3"}]
            saved = draft.change_fields("task_2_settings", source["source_sha256"], None, edits,
                                        save=True, principal=principal, drafts=storage)
            self.assertTrue(saved["saved"])
            self.assertEqual(path.read_text(), original)
            edited = draft.load("task_2_settings", principal=principal, drafts=storage)["draft_text"]
            self.assertIn("# keep this note", edited)
            self.assertIn("create_plots: true # status", edited)
            self.assertIn("bounds: [1, 3]", edited)
            with self.assertRaisesRegex(ValueError, "changed; reload"):
                draft.change_fields("task_2_settings", source["source_sha256"], None, edits,
                                    principal=principal, drafts=storage)

    def test_discovered_csv_fields_are_bounded(self):
        text = "parameter,default,station_1\nlimit,10,\n"
        fields = draft.discover("task_2_filters", text)
        self.assertEqual([f["path"] for f in fields], [[0, "default"], [0, "station_1"]])
        self.assertEqual(draft.apply_fields("task_2_filters", text, []), text)
        self.assertIn("limit,12,", draft.apply_fields("task_2_filters", text,
                      [{"path": [0, "default"], "value": "12"}]))
        with self.assertRaisesRegex(ValueError, "Unknown or duplicate"):
            draft.apply_fields("task_2_filters", text, [{"path": [1, "default"], "value": "12"}])

    def test_existing_csv_rows_with_omitted_trailing_empty_column_can_be_edited(self):
        text = "parameter,default,station_1,station_0\nlimit,10,12\n"
        self.assertEqual(draft.discover("task_1_parameters", text)[-1]["value"], "")
        updated = draft.apply_fields("task_1_parameters", text,
                                     [{"path": [0, "default"], "value": "11"}])
        draft.validate("task_1_parameters", text, updated)
        self.assertIn("limit,11,12,", updated)

    def test_csv_field_edit_preserves_unrelated_records_and_line_endings(self):
        text = "parameter,default,station_1\r\nfirst,10,\r\nsecond,20,\nthird,30,\r\n"
        updated = draft.apply_fields("task_2_filters", text,
                                     [{"path": [1, "default"], "value": "21"}])
        self.assertEqual(updated, "parameter,default,station_1\r\nfirst,10,\r\nsecond,21,\nthird,30,\r\n")
        draft.validate("task_2_filters", text, updated)


if __name__ == "__main__":
    unittest.main()
