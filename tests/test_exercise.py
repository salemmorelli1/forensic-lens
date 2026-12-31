import unittest
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

from forensic_lens.exercise import FIXTURES, exercise
from forensic_lens.fixtures import generate
from forensic_lens.storage import parse, pretty


class ReplayTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve() / "case"
        generate(self.root)

    def test_replay_matches_shipped_case(self):
        generated = exercise(self.root, created="2026-02-10T18:00:00Z")
        self.assertEqual(generated, exercise(FIXTURES, created="2026-02-10T18:00:00Z"))
        self.assertTrue(generated["anchor"]["matched"])
        self.assertEqual(
            generated["summary"],
            {
                "listed": 35,
                "changed": 3,
                "missing": 1,
                "unreadable": 0,
                "unlisted": 0,
                "custody_faults": 4,
                "direct": 8,
                "lineage_holds": 2,
                "reference_holds": 0,
                "matched": 31,
                "clear": 25,
                "review": 10,
                "origins": 19,
                "derived": 6,
                "duplicate_groups": 0,
            },
        )
        self.assertEqual(
            Counter(r["custody"] for r in generated["rows"]),
            {"Valid": 31, "Broken": 2, "Missing": 2},
        )

    def test_traces_source_after_byte_change(self):
        rows = {r["id"]: r for r in exercise(self.root)["rows"]}
        self.assertEqual(rows["E-105-01"]["finding"], "Changed")
        for i in ("E-105-02", "E-105-03"):
            self.assertEqual(rows[i]["blocked_by"], "E-105-01")
            self.assertEqual(rows[i]["content"], "Matched")
            self.assertEqual(rows[i]["custody"], "Valid")
        self.assertEqual(rows["E-108-02"]["finding"], "Missing")

    def test_broken_log_and_changed_record_coexist(self):
        f = self.root / "custody" / "E-105-01.json"
        events = parse(f.read_bytes())
        events[0]["step"] = True
        f.write_bytes(pretty(events))
        row = next(r for r in exercise(self.root)["rows"] if r["id"] == "E-105-01")
        self.assertEqual((row["content"], row["custody"]), ("Changed", "Broken"))
        self.assertFalse(row["events"])

    def test_detects_unlisted_sidecar(self):
        (self.root / "custody" / "unexpected.json").write_bytes(b"{}")
        self.assertEqual(exercise(self.root)["summary"]["unlisted"], 1)

    def test_invalid_links_rejected(self):
        manifest = self.root / "manifest.json"
        records = parse(manifest.read_bytes())
        records[0]["parent"] = "E-108-02"
        manifest.write_bytes(pretty(records))
        with self.assertRaisesRegex(ValueError, "parent"):
            exercise(self.root)

    def test_reference_format_change_blocks_clearance(self):
        manifest = self.root / "manifest.json"
        manifest.write_bytes(manifest.read_bytes() + b"\n")
        result = exercise(self.root)
        self.assertFalse(result["anchor"]["matched"])
        self.assertEqual(result["summary"]["clear"], 0)

    def test_extra_or_omitted_steps_are_invalid(self):
        f = self.root / "custody" / "E-101-01.json"
        events = parse(f.read_bytes())
        f.write_bytes(pretty(events[:2]))
        row = exercise(self.root)["rows"][0]
        self.assertEqual(row["custody"], "Broken")
        self.assertIn("three", row["custody_error"])

    def test_extra_json_keys_or_ambiguous_ids_rejected(self):
        manifest = self.root / "manifest.json"
        records = parse(manifest.read_bytes())
        manifest.write_bytes(pretty(records + [records[0]]))
        with self.assertRaises(ValueError):
            exercise(self.root)
