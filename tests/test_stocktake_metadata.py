"""Regression cases for the offline skill inventory's frontmatter subset."""
import importlib.util
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location(
    "stocktake_fixture", ROOT / "skills/skill-stocktake/scripts/inventory.py")
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


class StocktakeMetadataTests(unittest.TestCase):
    def test_six_original_wrapped_descriptions(self):
        # Original lines from c44d27e, including the local NMT adaptations of
        # Ivan Zamesin (v0.6.18, CC BY-NC-SA 4.0, see products/business-automation/THIRD_PARTY.md).
        cases = json.loads((ROOT / "tests/fixtures/skill-stocktake/wrapped.json").read_text())
        self.assertEqual(len(cases), 6)
        for name, lines in cases.items():
            with self.subTest(skill=name):
                body = "description: " + "\n  ".join(lines)
                text = f"---\nname: {name}\n{body}\n---\nBody"
                self.assertEqual(inventory.metadata(text),
                                 {"name": name, "description": " ".join(lines)})

    def test_stop_at_sibling_keys_and_exclude_comments(self):
        text = ("---\r\nname: demo\r\ndescription: Сравни условия\r\n"
                "  # note for maintainers\r\n  до и после\r\n"
                "metadata:\r\n  note: private\r\n---\r\n  unrelated")
        self.assertEqual(inventory.metadata(text), {"name": "demo", "description": "Сравни условия до и после"})

    def test_scalar_forms_and_nested_fields(self):
        for value, expected in [
            (">-\n  first\n  second", "first second"),
            ("|-\n  first\n  second", "first\nsecond"),
            ("first\n\n  next", "first\nnext"),
            ("'one # two'", "one # two"),
            ("plain text # comment", "plain text"),
            ("‘quoted’ and #tagged", "‘quoted’ and"),
            ("owner's guide\n  for C#", "owner's guide for C#"),
        ]:
            with self.subTest(value=value):
                data = inventory.metadata(f"---\nname: demo\ndescription: {value}\nother:\n  name: private\n---\n")
                self.assertEqual(data, {"name": "demo", "description": expected})
