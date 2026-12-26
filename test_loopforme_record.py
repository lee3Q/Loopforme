from practice_fixture import agreement, confirm_design
import json
import stat
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skills.loopforme import record


class RecordTest(unittest.TestCase):
    def test_cli_private_separate_runs(self):
        data = dict(executed=True, input="초안 v2", version="절차 v1",
                    result="초안 제목", result_by="AI", user_edit="직접 제목 변경",
                    tools=[dict(name="읽기", returned_scope="1~2쪽"),
                           dict(name="표", error="시간 초과"),
                           dict(name="추출", returned_scope="첫 행", error="중단")],
                    missing_evidence=["3쪽 원문"])
        with TemporaryDirectory() as directory:
            confirm_design(Path(directory))
            run = subprocess.run([sys.executable, record.__file__, directory],
                                 input=json.dumps(data), capture_output=True,
                                 text=True, check=True)
            path = Path(run.stdout.strip())
            self.assertEqual(path.parent, Path(directory) / "loop4me-private")
            self.assertEqual(stat.S_IMODE(path.parent.stat().st_mode), 0o700)
            self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o600)
            other = record.save(Path(directory), dict(executed=True, tools=[]))
            self.assertNotEqual(path, other)
            self.assertEqual(json.loads(other.read_text())["tools"], [])
            data["tools"][0]["error"] = "미확인"
            data["tools"][1]["returned_scope"] = "미확인"
            self.assertEqual(json.loads(path.read_text(encoding="utf-8")), dict(data, revision="v1-2"))

    def test_unobserved_is_unknown(self):
        saved = record.normalize(dict(executed=True, input=" ", version=None))
        for key in ("input", "version", "result", "result_by", "user_edit", "tools"):
            self.assertEqual(saved[key], "미확인")
            self.assertIn(key, saved["missing_evidence"])
        partial = record.normalize(dict(executed=True, tools=[dict(name="읽기")]))
        self.assertEqual(partial["tools"][0]["returned_scope"], "미확인")
        self.assertEqual(partial["tools"][0]["error"], "미확인")
        self.assertIn("tools[0].returned_scope/error", partial["missing_evidence"])

    def test_human_work_is_never_inferred_as_ai(self):
        for author in ("사용자", None):
            saved = record.normalize(dict(executed=True, result="수정본", result_by=author,
                                          user_edit="표 추가"))
            self.assertEqual(saved["result_by"], author or "미확인")
            self.assertEqual(saved["user_edit"], "표 추가")
        saved = record.normalize(dict(executed=True, result_by="AI", user_edit="표 추가"))
        self.assertEqual(saved["result"], "미확인")
        self.assertEqual(saved["result_by"], "미확인")

    def test_no_record_for_plans_or_malformed_evidence(self):
        with TemporaryDirectory() as directory:
            for data in ({}, dict(executed=False), dict(executed="true"),
                         dict(executed=True, tools=[dict(requested_scope="전체")]),
                         dict(executed=True, result_by="추측")):
                with self.assertRaises(ValueError):
                    record.save(Path(directory), data)
            self.assertEqual(list(Path(directory).iterdir()), [])

    def test_reject_shared_or_redirected_directory(self):
        with TemporaryDirectory() as directory:
            folder = Path(directory)
            private = folder / "loop4me-private"
            private.symlink_to(folder)
            with self.assertRaises(ValueError):
                record.save(folder, dict(executed=True))
            private.unlink()
            private.mkdir()
            private.chmod(0o755)
            with self.assertRaises(ValueError):
                record.save(folder, dict(executed=True))
            self.assertEqual(list(private.iterdir()), [])
