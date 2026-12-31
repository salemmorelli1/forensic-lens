import hashlib
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from forensic_lens import storage
from forensic_lens.case import audit, seal, transfer
from forensic_lens.model import topological
from forensic_lens.storage import canonical, parse, pretty, sha

T0 = "2026-02-01T10:00:00Z"
T1 = "2026-02-01T10:01:00Z"


class FolderTests(unittest.TestCase):
    def setUp(self):
        d = TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.base = Path(d.name).resolve()
        self.src = self.base / "Folder one"
        self.src.mkdir()
        self.f = self.src / "a.bin"
        self.f.write_bytes(b"abc")
        self.p = self.base / "sealed.json"
        self.new = self.base / "transfer.json"

    def start(self, parents=None):
        return seal(self.src, self.p, "LAB-1", "Custodian-A", parents, at=T0)

    def hand(self, pin, **kwargs):
        return transfer(
            self.src,
            self.p,
            pin,
            self.new,
            kwargs.get("actor", "Custodian-A"),
            kwargs.get("to", "Custodian-B"),
            at=kwargs.get("at", T1),
        )

    def test_known_answer_and_zero_length(self):
        (self.src / "zero").write_bytes(b"")
        data = audit(self.src, self.p, self.start())
        self.assertEqual(data["status"], "Clear")
        self.assertEqual(
            data["rows"][0]["observed"],
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )
        self.assertEqual(data["rows"][1]["observed"], hashlib.sha256(b"").hexdigest())
        self.assertEqual(data["summary"]["clear"], 2)

    def test_large_binary_utf8_paths_and_duplicates(self):
        data = os.urandom(storage.BLOCK * 2 + 257)
        self.f.write_bytes(data)
        folder = self.src / "nested files"
        folder.mkdir()
        (folder / "café.bin").write_bytes(data)
        result = audit(self.src, self.p, self.start())
        self.assertEqual(result["duplicates"][sha(data)], ["a.bin", "nested files/café.bin"])
        self.assertEqual(result["summary"]["origins"], 2)
        self.assertEqual(result["summary"]["derived"], 0)
        self.assertEqual(result["rows"][0]["size"], len(data))

    def test_transfer_preserves_previous_receipt_and_content(self):
        pin = self.start()
        original = self.p.read_bytes()
        next_pin = self.hand(pin)
        self.assertEqual(self.p.read_bytes(), original)
        self.assertEqual(sha(self.new.read_bytes()), next_pin)
        data = audit(self.src, self.new, next_pin)
        self.assertEqual(data["status"], "Clear")
        first, last = data["events"]
        self.assertEqual(first["hash"], last["prev"])
        self.assertEqual(last["holder"], "Custodian-B")
        self.assertEqual(self.f.read_bytes(), b"abc")

    def test_same_size_change_missing_and_extra(self):
        (self.src / "gone").touch()
        pin = self.start()
        self.f.write_bytes(b"xyz")
        (self.src / "gone").unlink()
        (self.src / "extra").touch()
        data = audit(self.src, self.p, pin)
        self.assertEqual(data["status"], "Review")
        self.assertEqual([r["finding"] for r in data["rows"]], ["Changed", "Unlisted", "Missing"])
        with self.assertRaisesRegex(ValueError, "Inventory differs"):
            self.hand(pin)
        self.assertFalse(self.new.exists())

    def test_untrusted_checkpoint_never_clears(self):
        self.start()
        data = audit(self.src, self.p, "1" * 64)
        self.assertFalse(data["anchor"]["matched"])
        self.assertEqual(data["summary"]["clear"], 0)
        self.assertEqual(data["rows"][0]["finding"], "Reference")
        with self.assertRaisesRegex(ValueError, "checkpoint"):
            self.hand("1" * 64)

    def test_tail_truncation_detected_even_when_remaining_chain_is_valid(self):
        latest = self.hand(self.start())
        data = audit(self.src, self.p, latest)
        self.assertEqual(data["rows"][0]["custody"], "Valid")
        self.assertEqual(data["status"], "Review")
        self.assertFalse(data["anchor"]["matched"])

    def test_actor_roles_self_transfer_and_time(self):
        pin = self.start()
        for args in (
            dict(actor="Unknown"),
            dict(to="Custodian-A"),
            dict(at=T0),
            dict(at="2026-01-01T12:00:00Z"),
            dict(at="bad"),
        ):
            with self.subTest(args=args), self.assertRaises(ValueError):
                self.hand(pin, **args)
        self.assertFalse(self.new.exists())

    def test_break_each_chain_field_even_if_receipt_pin_matches(self):
        self.hand(self.start())
        blob = self.new.read_bytes()
        for key, value in dict(
            seq=True,
            actor="Other",
            at=T0,
            prev="1" * 64,
            manifest="0" * 64,
            hash="2" * 64,
            action="Seal",
            holder="Custodian-A",
        ).items():
            with self.subTest(key=key):
                obj = parse(blob)
                last = obj["events"][-1]
                last[key] = value
                if key != "hash":
                    last["hash"] = sha(canonical({k: v for k, v in last.items() if k != "hash"}))
                raw = pretty(obj)
                self.new.write_bytes(raw)
                report = audit(self.src, self.new, sha(raw))
                self.assertEqual(report["summary"]["custody_faults"], 1)
                self.assertIn("Event 2", report["issues"][0])
                self.assertFalse(report["events"])

    def test_missing_custody_and_multiple_issues(self):
        pin = self.start()
        obj = parse(self.p.read_bytes())
        obj["events"] = []
        self.p.write_bytes(pretty(obj))
        self.f.unlink()
        data = audit(self.src, self.p, pin)
        self.assertFalse(data["anchor"]["matched"])
        self.assertEqual(data["summary"]["missing"], 1)
        self.assertEqual(data["summary"]["custody_faults"], 1)
        self.assertEqual(data["summary"]["review"], 1)

    def test_inventory_receipt_binding(self):
        self.start()
        data = parse(self.p.read_bytes())
        data["manifest"]["files"][0]["size"] = 4
        raw = pretty(data)
        self.p.write_bytes(raw)
        report = audit(self.src, self.p, sha(raw))
        self.assertIn("Manifest binding", report["issues"][0])
        self.assertEqual(report["rows"][0]["content"], "Changed")

    def test_derived_holds_propagate_only_through_declared_links(self):
        for fname in ("b", "c", "d"):
            (self.src / fname).write_text("abc")
        j = self.base / "links.json"
        j.write_bytes(pretty({"b": "a.bin", "c": "b"}))
        pin = self.start(j)
        self.f.unlink()
        data = audit(self.src, self.p, pin)
        self.assertEqual(data["summary"]["lineage_holds"], 2)
        self.assertEqual(data["rows"][2]["depth"], 2)
        self.assertEqual(data["rows"][2]["blocked_by"], "a.bin")
        self.assertEqual(data["rows"][3]["finding"], "Clear")

    def test_bad_link_maps(self):
        (self.src / "b").touch()
        j = self.base / "links.json"
        for links in (
            {"a.bin": "b", "b": "a.bin"},
            {"b": "z"},
            {"unknown": "a.bin"},
            {"a.bin": "a.bin"},
            {"b": "../outside"},
            ["a"],
        ):
            with self.subTest(links=links):
                j.write_bytes(pretty(links))
                with self.assertRaises(ValueError):
                    self.start(j)
                self.assertFalse(self.p.exists())

    def test_deep_forest_is_iterative(self):
        links = {str(i): str(i - 1) for i in range(5000, 0, -1)}
        links["0"] = None
        self.assertEqual(topological(links), [str(i) for i in range(5001)])

    def test_reject_in_tree_outputs_and_overwrite(self):
        with self.assertRaisesRegex(ValueError, "outside"):
            seal(self.src, self.src / "new.json", "FL", "A")
        pin = self.start()
        with self.assertRaisesRegex(ValueError, "outside"):
            transfer(self.src, self.p, pin, self.src / "new.json", "Custodian-A", "B")
        with self.assertRaisesRegex(ValueError, "exists"):
            self.start()
        self.assertEqual(pin, sha(self.p.read_bytes()))

    def test_no_files_or_invalid_alias(self):
        with self.assertRaises(ValueError):
            seal(self.src, self.p, "invalid case", "A")
        self.f.unlink()
        with self.assertRaisesRegex(ValueError, "Empty"):
            self.start()

    def test_broken_or_linked_paths_are_never_read(self):
        pin = self.start()
        outside = self.base / "external"
        outside.write_bytes(b"external content")
        link = self.src / "link"
        try:
            link.symlink_to(outside)
        except OSError:
            self.skipTest("Symlink creation unavailable")
        result = audit(self.src, self.p, pin)
        self.assertIsNone(result["rows"][1]["observed"])
        self.assertEqual(result["summary"]["unreadable"], 1)
        self.assertEqual(result["summary"]["unlisted"], 1)
        with self.assertRaisesRegex(ValueError, "Incomplete"):
            seal(self.src, self.new, "FL", "A")
        alias = self.base / "alias"
        alias.symlink_to(self.src, target_is_directory=True)
        with self.assertRaises(ValueError):
            audit(alias, self.p, pin)

    def test_read_error_is_distinct_from_missing(self):
        pin = self.start()
        original = storage._read

        def fake(path, *args):
            if path == self.f:
                raise PermissionError
            return original(path, *args)

        with patch.object(storage, "_read", fake):
            data = audit(self.src, self.p, pin)
        self.assertEqual(data["summary"]["missing"], 0)
        self.assertEqual(data["summary"]["unreadable"], 1)
