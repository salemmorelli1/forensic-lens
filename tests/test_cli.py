import unittest
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory

from forensic_lens.__main__ import main
from forensic_lens.exercise import exercise
from forensic_lens.report import render
from forensic_lens.storage import namecheck, parse, sha


class CliTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name).resolve()
        self.src = self.base / "Working copy"
        self.src.mkdir()
        self.f = self.src / "report & draft.bin"
        self.f.write_bytes(b"DO_NOT_EMBED_MY_BYTES")
        self.p = self.base / "Case_01.json"
        self.out = self.base / "Review"
        self.pin = self.call(
            0, "seal", self.src, "--actor", "A", "--case", "CASE_01", "--out", self.p
        )
        self.assertEqual(self.pin, sha(self.p.read_bytes()))

    def call(self, expected, *args):
        stdout, stderr = StringIO(), StringIO()
        with redirect_stdout(stdout), redirect_stderr(stderr):
            rc = main(list(map(str, args)))
        self.assertEqual(rc, expected, stderr.getvalue())
        return stdout.getvalue().strip()

    def check_copy(self, rc, pin=None, out=None):
        return self.call(
            rc,
            "audit",
            self.src,
            "--receipt",
            self.p,
            "--pin",
            pin or self.pin,
            "--out",
            out or self.out,
        )

    def test_clean_report_package_and_privacy(self):
        self.check_copy(0)
        self.assertEqual(
            {p.name for p in self.out.iterdir()},
            {"index.html", "report.json", "brief.txt", "SHA256SUMS.txt"},
        )
        for line in (self.out / "SHA256SUMS.txt").read_text().splitlines():
            expected, path = line.split("  ")
            raw = (self.out / path).read_bytes()
            self.assertEqual(sha(raw), expected)
            self.assertNotIn(self.f.read_bytes(), raw)
            self.assertNotIn(str(self.base).encode(), raw)
        html = (self.out / "index.html").read_text(encoding="utf-8")
        embedded = html.split('id="report">', 1)[1].split("</script>", 1)[0]
        self.assertEqual(parse(embedded.encode()), parse((self.out / "report.json").read_bytes()))
        self.assertNotIn("%%DATA%%", html)
        self.assertIn("connect-src 'none'", html)

    def test_existing_report_and_output_under_input_rejected(self):
        self.check_copy(0)
        before = (self.out / "report.json").read_bytes()
        self.f.unlink()
        self.check_copy(2)
        self.assertEqual((self.out / "report.json").read_bytes(), before)
        self.check_copy(2, out=self.src / "report")
        self.assertFalse((self.src / "report").exists())

    def test_changed_copy_written_even_on_exit_one(self):
        self.f.write_bytes(b"one new byte")
        self.check_copy(1)
        self.assertIn("[Changed]", (self.out / "brief.txt").read_text(encoding="utf-8"))
        self.assertEqual(self.f.read_bytes(), b"one new byte")

    def test_invalid_pin_reference_and_aliases_fail(self):
        self.check_copy(2, pin="bad-pin")
        self.p.write_bytes(b'{"schema":"x","schema":"y"}')
        self.check_copy(2)
        self.assertFalse(self.out.exists())

    def test_pin_mismatch_writes_provisional_report(self):
        self.check_copy(1, pin="a" * 64)
        obj = parse((self.out / "report.json").read_bytes())
        self.assertFalse(obj["anchor"]["matched"])
        self.assertEqual(obj["summary"]["clear"], 0)

    def test_script_delimiters_are_inert(self):
        data = exercise()
        text = "</script><p>marker & text</p>"
        data["rows"][0]["note"] = text
        html = render(data)
        self.assertNotIn(text.encode(), html)
        self.assertEqual(html.count(b"</script>"), 2)
        self.assertIn(b"\\u003c/script\\u003e", html)

    def test_portable_path_rules(self):
        for name in (
            "",
            "./a",
            "../a",
            "a/../b",
            "C:/file",
            r"a\b",
            "/a",
            "a//b",
            "a.",
            "a ",
            "a\nb",
            "foo\u202ebar",
            "NUL.txt",
        ):
            with self.subTest(name=name), self.assertRaises(ValueError):
                namecheck(name)

    def test_demonstration_produces_review_without_operational_error(self):
        output = self.call(0, "demo", "--out", self.out)
        self.assertIn("Exercise reproduced.", output)
        self.assertEqual(parse((self.out / "report.json").read_bytes())["status"], "Review")

    def test_cli_transfer_then_audit(self):
        target = self.base / "new.json"
        new_pin = self.call(
            0,
            "transfer",
            self.src,
            "--receipt",
            self.p,
            "--pin",
            self.pin,
            "--actor",
            "A",
            "--to",
            "B",
            "--out",
            target,
        )
        self.assertEqual(len(new_pin), 64)
        self.p = target
        self.check_copy(0, pin=new_pin)
        data = parse((self.out / "report.json").read_bytes())
        self.assertEqual(data["events"][-1]["holder"], "B")
