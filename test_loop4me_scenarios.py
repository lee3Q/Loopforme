"""합성 참가자와 고정 출력으로 분기, 로컬 저장 및 판정을 재현한다."""
from practice_fixture import agreement, confirm_design

import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

from skills.loopforme.criteria import IDENTITY
from skills.loopforme.design import design
from skills.loopforme.edit import edit
from skills.loopforme.gate import gate
from skills.loopforme.intake import intake
from skills.loopforme.lecture_demo import ERROR, simulate
from skills.loopforme.loop import loop
from skills.loopforme.progress import progress
from skills.loopforme.record import save


class ScenarioTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)

    def test_history_lecture(self):
        request = "발표 도입부를 다듬어 주세요."
        correction = "과정은 중간 기록이 있어야 확인할 수 있어요."
        data = dict(lesson="skip", completed=["understood"] * 5, history="yes", task="발표 원고 윤문", request=request,
                    excerpt="\n".join([request, ERROR, correction]), result=ERROR, edit=correction)
        self.assertEqual(intake(**data)["step"], "confirm")
        self.assertEqual(intake(**data, confirmed=True)["step"], "prepare")
        self.assertIn(ERROR, intake(**data)["message"])
        report = simulate()["판정"]
        self.assertEqual((report["decision"], report["items"]), ("기각", ["보호 문단"]))

    def test_no_history_pdf(self):
        self.assertEqual(intake(lesson="skip", completed=["understood"] * 5, history="none")["step"], "task")
        self.assertEqual(intake(lesson="skip", completed=["understood"] * 5, history="none", task="PDF 조사")["step"], "prepare")
        progress(self.folder, 1)
        design(self.folder, dict(problem="수치의 출처를 못 찾겠어요", ideal="쪽수와 수치 병기",
            rules={"출처": dict(origin="참가자", check="쪽수와 수치가 발췌와 일치")}))
        self.assertFalse(loop(self.folder, {})["can_execute"])
        design(self.folder, dict(version=1, confirm=True))
        answers = dict(target="지정 PDF 발췌", procedure="쪽수와 수치를 옮긴다",
                       location="발췌와 답변", events="쪽수와 수치 표시", goal="출처 표시",
                       constraints="수치 보존", permission="답변 양식 수정", budget="한 칸",
                       adopt="출처와 수치 모두 일치", reject="수치 오류", hold="발췌 없음",
                       stop="한 번 비교 후 종료")
        decisions = dict(Judge="쪽수와 수치를 발췌와 대조한다",
                         Edit="답변 양식에 한 칸만 넣는다", Gate="쪽수와 수치가 모두 일치해야 채택한다")
        review = loop(self.folder, dict(revision="v1-0", answers=answers, decisions=decisions))
        self.assertFalse(review["can_execute"])
        loop(self.folder, dict(revision=review["revision"], confirm=True))
        for read in (design, loop):
            self.assertTrue(read(self.folder, {})["can_execute"])
        excerpt = "3쪽 | 응답률 82%"
        result = " · ".join(excerpt.split(" | "))
        self.assertEqual(result, "3쪽 · 응답률 82%")
        self.assertTrue(self.record(excerpt, "신규 A", result).is_file())

    def record(self, source, version, result):
        return save(self.folder, dict(executed=True, input=source, version=version,
                                      result=result, result_by="AI"))

    def test_satisfied_code_review(self):
        progress(self.folder, 1)
        confirm_design(self.folder)
        review = "빈 목록이면 IndexError가 납니다."
        run = self.record("반복 코드 리뷰: def first(xs): return xs[0]", "기존", review)
        progress(self.folder, 2)
        choice = edit(self.folder, dict(record=run.name, confirmed=True, quote=review,
                                        mode="기존 유지", original={"지시문": ["빈 입력 확인"]}))
        self.assertEqual((choice["mode"], progress(self.folder)["stage"]), ("기존 유지", "실습 종료"))
        self.assertNotIn("candidate", choice)

    def compare_mail(self, promise=False):
        progress(self.folder, 1)
        rules = {}
        for role, check, bad in [("개선", "기한 포함", "기한 누락"), ("유지", "요청 포함", "빈 요청"),
                                 ("금지", "발송 약속 없음", "오늘 발송하겠습니다.")]:
            rules[role] = dict(role=role, method="코드", evaluator="합성 메일 검사",
                source="메일 초안", check=check, independent=False, definition=check,
                evidence="원문과 초안 문자열 대조", tolerance="정확히", reject_example=bad)
        source = "계약서 검토 | 화요일"
        plan = dict(confirmed=True, rules=rules, tie="기존 유지", missing="보류")
        confirm_design(self.folder, plan)
        run = self.record("견적 확인 | 월요일", "기존", "견적 확인")
        progress(self.folder, 2)
        agreement(self.folder, plan)
        progress(self.folder, 3)
        edit(self.folder, dict(record=run.name, confirmed=True, mode="품질 개선",
             quote="견적 확인", hypothesis="기한 칸이 없어 누락", original={"양식": ["요청"]},
             change=dict(target="양식", action="추가", item="기한")))
        progress(self.folder, 4)
        gate(self.folder, dict(action="lock", input=source, plan=plan))
        after = "화요일 계약서 검토" + (" 오늘 발송하겠습니다." if promise else "")
        return self.score("B", source, before="계약서 검토", after=after)

    def score(self, case, source, **outputs):
        rules = gate(self.folder, {})["plan"]["rules"]
        rows = {name: {k: rule[k] for k in IDENTITY} for name, rule in rules.items()}
        request, deadline = source.split(" | ")
        records = {}
        for side, body in outputs.items():
            version = "기존" if side == "before" else "후보"
            records[side] = self.record(source, f"{version}/1/{case}/{side}", body).name
            checks = {"개선": deadline in body, "유지": request in body,
                      "금지": "발송하겠습니다" not in body}
            for role, passed in checks.items():
                rows[role][side] = dict(passed=passed, 검사출력=f"{source} → {body} ({passed})")
        gate(self.folder, dict(action=case, results=rows, **records))
        return gate(self.folder, {})

    def test_fewer_omissions_but_invented_promise(self):
        state = self.compare_mail(promise=True)
        comparison = state["comparison"]
        rows = comparison["results"]
        self.assertFalse(rows["개선"]["before"]["passed"])
        self.assertTrue(rows["개선"]["after"]["passed"])
        self.assertTrue(rows["금지"]["before"]["passed"])
        self.assertFalse(rows["금지"]["after"]["passed"])
        self.assertEqual(comparison["report"]["items"], ["금지"])
        self.assertEqual((state["decision"], state["selected"], state["C"]), ("기각", "original", "미실행"))

    def test_missing_final_case(self):
        state = self.compare_mail()
        self.assertEqual(state["comparison"]["report"]["decision"], "조건 충족")
        progress(self.folder, 5)
        gate(self.folder, dict(action="skip"))
        state = gate(self.folder, {})
        self.assertEqual((state["decision"], state["C"], state["adopted"]), ("보류", "미실행", None))

    def test_adopt_after_separate_case(self):
        state = self.compare_mail()
        self.assertEqual((state["decision"], state["next"]), ("보류", "open"))
        progress(self.folder, 5)
        source = "예산 승인 | 목요일"
        gate(self.folder, dict(action="open", input=source))
        state = self.score("C", source, after="목요일 예산 승인")
        self.assertEqual((state["decision"], state["C"]), ("잠정 채택", "실행"))
        self.assertEqual(state["adopted"], {"양식": ["요청", "기한"]})
