import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

from skills.loopforme.build_checks import build, validate


class GeneratedChecks(unittest.TestCase):
    def test_standalone(self):
        with TemporaryDirectory() as tmp:
            folder = Path(tmp)
            spec = {"confirmed": True, "version": "v1", "rules": {
                "action": {"op": "contains", "value": "검토"},
                "promise": {"op": "excludes", "value": "확정"},
                "protected": {"op": "paragraph", "value": "내 말 그대로."},
                "size": {"op": "max_chars", "value": 50}}}
            checker = build(folder, spec)
            self.assertNotEqual(checker, build(folder, spec))
            self.assertFalse(checker.stat().st_mode & 0o077)
            output = folder / "out.txt"

            def run(expected=0):
                p = subprocess.run([sys.executable, "-I", checker, output],
                                   capture_output=True, text=True)
                self.assertEqual(p.returncode, expected, p.stderr)
                return json.loads(p.stdout)

            self.assertEqual(run(2)["status"], "보류")
            output.write_text("", encoding="utf-8")
            self.assertEqual(run(2)["status"], "보류")
            output.write_bytes("검토 부탁드립니다.\r\n\r\n내 말 그대로.\r\n".encode())
            good = run()
            self.assertTrue(all(row["passed"] for row in good["results"].values()))
            output.write_text("확정\n\n내 말 그대로. 바꿈", encoding="utf-8")
            bad = run()
            self.assertNotEqual(good["sha256"], bad["sha256"])
            for name in ("promise", "protected", "action"):
                self.assertFalse(bad["results"][name]["passed"])

    def test_invalid(self):
        for spec in ({}, {"confirmed": True, "version": "1", "rules": {
                "size": {"op": "max_chars", "value": True}}}):
            with self.assertRaises(ValueError):
                validate(spec)
