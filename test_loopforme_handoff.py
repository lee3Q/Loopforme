from practice_fixture import agreement, confirm_design
import itertools
import json
import subprocess
import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import test_loopforme_gate as fixtures
from skills.loopforme.edit import edit
from skills.loopforme.gate import gate
from skills.loopforme.handoff import handoff
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class HandoffTest(unittest.TestCase):
    def setUp(self):
        self.case = fixtures.GateTest()
        self.addCleanup(self.case.doCleanups)
        self.case.setUp()
        self.folder = self.case.folder
        self.data = {"업무": "요청 작성", "근거 요약": "평가표 대조", "변경점": "마감 칸 추가",
                     "채택 조건": "마감 명시와 노출 방지", "다음 확인 시점": "다음 월요일",
                     "confirmed": True, "retain": ["share", "private"],
                     "재사용 후보": "작성 전에 필수 항목 대조"}

    def check_files(self, state, comparison):
        paths = handoff(self.folder, self.data)
        share, private = Path(paths["share"]), Path(paths["private"])
        self.assertEqual(share.parent, self.folder)
        self.assertEqual(private.parent, self.folder / "loop4me-private")
        self.assertEqual(private.stat().st_mode & 0o077, 0)
        page = share.read_text()
        replay = json.loads(private.read_text())
        self.assertEqual(replay["판정 근거"], state)
        self.assertEqual(replay["채택본"], state["adopted"])
        self.assertEqual(replay["기존 절차"], state["original"])
        self.assertIn("비교 결과  " + comparison, page)
        self.assertIn("최종 결정  " + state["decision"], page)
        for key, value in self.data.items():
            if key not in ("confirmed", "retain", "재사용 후보"):
                self.assertIn(f"{key}  {value}", page)
        self.assertIn("이번 과제에서 해결한 것", page)
        self.assertIn("다음 업무에 재사용할 후보 (미검증)  " + self.data["재사용 후보"], page)
        self.assertEqual(replay["요약"]["다음 업무에 재사용할 후보"], self.data["재사용 후보"])
        for raw in ("제목", "연습", "주소 노출", "최종 입력", "json", "loop4me-private"):
            self.assertNotIn(raw, page)
        with self.assertRaises(ValueError):
            handoff(self.folder, self.data)
        self.assertEqual(page, share.read_text())
        return replay

    def test_reject_b(self):
        gate(self.folder, self.case.lock)
        self.case.rows["금지"]["after"] = dict(passed=False, 관찰="주소 노출")
        state = gate(self.folder, self.case.pair())
        with self.assertRaises(ValueError):
            handoff(self.folder, self.data)
        self.data["재검증 조건"] = "새 요청에서 노출 여부 확인"
        replay = self.check_files(state, "B 기각 · C 미실행")
        self.assertEqual(replay["요약"]["재검증 조건"], self.data["재검증 조건"])
        self.assertEqual(replay["채택본"], state["original"])

    def test_reject_c(self):
        self.case.open_case()
        self.case.rows["개선"]["after"]["passed"] = False
        self.data["재검증 조건"] = "새 사례 확보"
        replay = self.check_files(self.case.final(), "B 조건 충족 · C 기각")
        self.assertEqual(replay["채택본"], replay["기존 절차"])

    def test_provisional(self):
        self.case.open_case()
        state = self.case.final()
        replay = self.check_files(state, "B 조건 충족 · C 잠정 채택")
        self.assertEqual(replay["채택본"], state["candidate"])

    def test_tie(self):
        gate(self.folder, self.case.lock)
        self.case.rows["개선"]["before"]["passed"] = True
        self.check_files(gate(self.folder, self.case.pair()), "B 기존 유지 · C 미실행")

    def test_hold_preview_and_validation(self):
        gate(self.folder, self.case.lock)
        with self.assertRaises(ValueError):
            handoff(self.folder, self.data)
        state = gate(self.folder, {"action": "skip"})
        for key in self.data.keys() - {"retain", "재사용 후보"}:
            with self.assertRaises(ValueError):
                handoff(self.folder, {k: v for k, v in self.data.items() if k != key})
        for extra in ({"최종 결정": "채택"}, {"업무": "연습"}, {"업무": "a@example.org"},
                      {"업무": "줄\n변경"}, {"업무": "가"*101}, {"업무": "/private/a"}):
            with self.assertRaises(ValueError):
                handoff(self.folder, self.data | extra)
        preview = subprocess.check_output(
            [sys.executable, "-B", "skills/loopforme/handoff.py", self.folder],
            input=json.dumps(dict(self.data, confirmed=False)), text=True)
        self.assertIn("보류", json.loads(preview)["preview"])
        self.assertFalse((self.folder / "loop4me-share.txt").exists())
        self.assertFalse((self.folder / "loop4me-private/replay.json").exists())
        replay = self.check_files(state, "B 미실행 · C 미실행")
        self.assertIsNone(replay["채택본"])

    def test_resume_only_identical_private_copy(self):
        gate(self.folder, self.case.lock)
        gate(self.folder, {"action": "skip"})
        paths = handoff(self.folder, self.data)
        share, private = Path(paths["share"]), Path(paths["private"])
        original = private.stat().st_ino
        page = share.read_text()
        share.unlink()
        with self.assertRaises(ValueError):
            handoff(self.folder, dict(self.data, 업무="다른 작업"))
        self.assertFalse(share.exists())
        handoff(self.folder, self.data)
        self.assertEqual(original, private.stat().st_ino)
        self.assertEqual(page, share.read_text())

    def test_retention_combinations(self):
        skill = Path("skills/loopforme/SKILL.md")
        original = skill.read_bytes()
        files = {"share": "loop4me-share.txt", "private": "loop4me-private/replay.json",
                 "feedback": "loop4me-private/feedback.json"}
        for flags in itertools.product((False, True), repeat=3):
            scope = list(itertools.compress(files, flags))
            with self.subTest(scope=scope):
                case = fixtures.GateTest()
                self.addCleanup(case.doCleanups)
                case.setUp()
                gate(case.folder, case.lock)
                gate(case.folder, {"action": "skip"})
                data = dict(self.data, retain=scope)
                if "feedback" in scope:
                    data["feedback"] = "질문을 짧게 해 주세요"
                before = set(case.folder.rglob("*"))
                handoff(case.folder, dict(data, confirmed=False))
                self.assertEqual(before, set(case.folder.rglob("*")))
                result = handoff(case.folder, data)
                self.assertEqual(set(result), set(scope) if scope else {"preview"})
                self.assertEqual(set(case.folder.rglob("*")) - before,
                                 {case.folder / files[key] for key in scope})
                for key in scope:
                    path = case.folder / files[key]
                    self.assertEqual(path.stat().st_mode & 0o077, 0)
                    if key == "feedback":
                        self.assertEqual(json.loads(path.read_text()), {"feedback": data["feedback"]})
                    else:
                        self.assertNotIn("질문을 짧게", path.read_text())
                self.assertEqual(skill.read_bytes(), original)

    def test_no_implied_retention_or_reuse(self):
        gate(self.folder, self.case.lock)
        gate(self.folder, {"action": "skip"})
        before = set(self.folder.rglob("*"))
        del self.data["retain"], self.data["재사용 후보"]
        preview = handoff(self.folder, self.data)["preview"]
        self.assertIn("재사용할 후보 (미검증)  없음", preview)
        for extra in ({"retain": True}, {"retain": ["share", "skill"]},
                      {"retain": ["feedback"]}, {"retain": ["private"], "feedback": "비공개"},
                      {"retain": ["share"], "재사용 후보": "a@example.com"}):
            with self.assertRaises(ValueError):
                handoff(self.folder, self.data | extra)
        self.assertEqual(before, set(self.folder.rglob("*")))

    def test_no_change(self):
        with TemporaryDirectory() as tmp:
            self.folder = Path(tmp)
            progress(self.folder, 1)
            confirm_design(self.folder)
            record = save(self.folder, dict(executed=True, input="연습", version="기존",
                                            result="제목", result_by="AI"))
            progress(self.folder, 2)
            state = edit(self.folder, dict(record=record.name, confirmed=True, mode="기존 유지",
                                           quote="제목", original={"양식": ["제목"]}))
            del self.data["변경점"], self.data["채택 조건"]
            self.data["근거 요약"] = "현재 양식에 만족"
            self.check_files(state, "해당 없음")


class TakeawayTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name) / "개인 실습"
        self.data = {
            "confirmed": False,
            "status": "중단",
            "adr": {"배경과 목표": "메일 기한 누락 줄이기", "결정과 이유": "미정",
                    "검토한 대안": "미정", "관측과 판정": "미실행", "남은 질문": "기한을 어디서 가져올까?"},
            "loop": {"다음에 준비할 입력": "요청서", "Run · 실행": "요청서로 초안 작성",
                     "Trace · 기록": "미정", "Judge · 평가": "미정", "Edit · 수정": "미정",
                     "Gate · 채택 결정": "미실행", "종료 조건": "미정",
                     "다음에 이어갈 행동": "요청서에서 기한 확인"},
        }

    def test_preview_without_existing_practice_and_save_after_approval(self):
        from skills.loopforme.handoff import takeaway

        command = [sys.executable, "-B", "skills/loopforme/handoff.py", "--takeaway"]
        preview = json.loads(subprocess.check_output(command, input=json.dumps(self.data), text=True))["preview"]
        self.assertIn("실습 상태 · 중단", preview["ADR.md"])
        self.assertIn("미실행", preview["ADR.md"])
        self.assertIn("요청서에서 기한 확인", preview["LOOP.md"])
        self.assertFalse(self.folder.exists())
        self.assertEqual(takeaway(self.folder, self.data), {"preview": preview})
        self.assertFalse(self.folder.exists())

        approved = dict(self.data, confirmed=True)
        with self.assertRaises(ValueError):
            takeaway(None, approved)
        saved = json.loads(subprocess.check_output(command + [str(self.folder)],
                           input=json.dumps(approved), text=True))
        for filename, content in preview.items():
            path = Path(saved["saved"][filename])
            self.assertEqual(path.read_text(), content)
            self.assertEqual(path.stat().st_mode & 0o077, 0)
        self.assertEqual(takeaway(self.folder, approved), saved)

    def test_only_selected_takeaway_is_written(self):
        from skills.loopforme.handoff import takeaway

        for name in ("ADR.md", "LOOP.md"):
            folder = self.folder / name[:-3]
            preview = takeaway(folder, self.data, only=name)["preview"]
            self.assertEqual(list(preview), [name])
            self.assertFalse(folder.exists())
            takeaway(folder, dict(self.data, confirmed=True), only=name)
            self.assertEqual({p.name: p.read_text() for p in folder.iterdir()}, preview)

    def test_existing_stage_is_preserved(self):
        from skills.loopforme.handoff import takeaway

        self.folder.mkdir()
        marker = self.folder / ".ADR.md.tmp"
        marker.write_text("기존 초안")
        with self.assertRaises(FileExistsError):
            takeaway(self.folder, dict(self.data, confirmed=True))
        self.assertEqual(list(self.folder.iterdir()), [marker])
        self.assertEqual(marker.read_text(), "기존 초안")

    def test_does_not_overwrite_and_allows_retry_after_partial_save(self):
        from skills.loopforme.handoff import takeaway

        self.folder.mkdir()
        loop = self.folder / "LOOP.md"
        loop.write_text("내 루프")
        approved = dict(self.data, confirmed=True)
        with self.assertRaises(ValueError):
            takeaway(self.folder, approved)
        self.assertEqual(loop.read_text(), "내 루프")
        self.assertFalse((self.folder / "ADR.md").exists())

        preview = takeaway(None, self.data)["preview"]
        loop.write_text(preview["LOOP.md"])
        inode = loop.stat().st_ino
        takeaway(self.folder, approved)
        self.assertEqual(loop.stat().st_ino, inode)
        self.assertEqual((self.folder / "ADR.md").read_text(), preview["ADR.md"])
