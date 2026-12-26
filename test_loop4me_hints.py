"""설계 힌트에서 참가자가 선택한 안만 반영하고 출처와 재개 위치를 확인한다."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from skills.loopforme.design import design
from skills.loopforme.lesson import lesson
from skills.loopforme.loop import loop

OPTIONS = {
    "Judge": ["요청서와 메일의 기한을 직접 대조한다", "날짜를 코드로 대조하고 애매하면 직접 본다"],
    "Edit": ["양식에 기한 칸만 추가한다", "지시문에 기한 보존 한 줄만 추가한다"],
    "Gate": ["기한 누락이 줄고 새 약속이 없어야 한다", "필수 조건을 지키고 재요청도 줄어야 한다"],
}


class HintTest(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        design(self.folder, dict(problem="기한 누락", ideal="기한 보존",
                                 rules={"기한": dict(origin="참가자", check="기한 대조")}))
        design(self.folder, dict(version=1, confirm=True))
        self.state = loop(self.folder, {})
        self.answers = dict(target="메일", procedure="기존 초안", location="원문과 결과",
                            events="기한과 약속", goal="누락 개선", constraints="새 약속 금지",
                            permission="양식", budget="한 칸", adopt="기한 유지", reject="새 약속",
                            hold="증거 부족", stop="새 사례 한 번")
        self.send(answers=self.answers)

    def send(self, **data):
        self.state = loop(self.folder, dict(revision=self.state["revision"], **data))
        self.assertEqual(self.state, loop(self.folder, {}))
        return self.state

    def offer(self, node="Judge"):
        return self.send(hint=dict(node=node, options=OPTIONS[node]))

    def test_each_decision_offers_help_and_needs_separate_adoption(self):
        for node, pick in zip(OPTIONS, [2, 1, 1]):
            self.assertEqual(self.state["step"], node)
            self.assertIn("모르겠어요", self.state["message"])
            offer = self.offer(node)
            for value in OPTIONS[node]:
                self.assertIn(value, offer["message"])
            self.assertNotIn(node, offer["decisions"])
            with self.assertRaises(ValueError):
                self.send(adopt_hint=True)
            chosen = self.send(pick=pick)
            self.assertIn(OPTIONS[node][pick - 1], chosen["message"])
            self.assertNotIn(node, chosen["decisions"])
            self.assertFalse(chosen["can_execute"])
            with self.assertRaises(ValueError):
                self.send(confirm=True)
            saved = self.send(adopt_hint=True)
            self.assertEqual(saved["decisions"][node], OPTIONS[node][pick - 1])
            self.assertIn(node, saved["assisted"])
            self.assertNotIn("hint", saved)
        self.assertEqual(self.state["step"], "review")
        self.assertFalse(self.state["can_execute"])
        ready = self.send(confirm=True)
        self.assertTrue(ready["can_execute"])
        self.assertEqual(ready["sheet"].count("AI 제안 · 참가자 채택"), 3)
        self.assertIn("보기 두 개", ready["prompt"])

    def test_decline_rephrase_or_choose_again(self):
        self.offer()
        self.send(pick=1)
        self.send(pick=2)
        self.assertEqual(self.state["hint"]["pick"], 2)
        self.send(adopt_hint=False)
        self.assertFalse(self.state["decisions"])
        self.send(decisions={"Judge": "요일과 날짜를 따로 읽고 확인한다"})
        self.assertEqual(self.state["step"], "Edit")
        self.assertNotIn("assisted", self.state)
        self.offer("Edit")
        self.send(pick=1)
        self.send(adopt_hint=True)
        self.send(answers={"budget": "두 줄"})
        self.assertEqual(self.state["step"], "Edit")
        self.assertNotIn("assisted", self.state)
        self.assertNotIn("Edit", self.state["decisions"])

    def test_stale_number_and_replaced_options(self):
        self.offer()
        self.send(pick=2)
        previous = self.state["revision"]
        self.send(hint=dict(node="Judge", options=list(reversed(OPTIONS["Judge"]))))
        self.assertNotIn("pick", self.state["hint"])
        with self.assertRaises(ValueError):
            loop(self.folder, dict(revision=previous, adopt_hint=True))
        with self.assertRaises(ValueError):
            self.send(adopt_hint=True)
        for bad in [0, 3, True, "1", None]:
            with self.assertRaises(ValueError):
                self.send(pick=bad)
        self.assertEqual(loop(self.folder, {}), self.state)

    def test_reject_help_or_number_as_plain_decision(self):
        for words in ("잘 모르겠어요", "힌트 주세요", "힌트 부탁해요", "선택지", "같이 생각해 줘", "2번이요"):
            with self.subTest(words=words), self.assertRaises(ValueError):
                self.send(decisions={"Judge": words})
        for hint in [None, {}, dict(node="Gate", options=OPTIONS["Gate"]),
                     dict(node="Judge", options=["같은 방법", "같은 방법 "]),
                     dict(node="Judge", options=["한 가지뿐"]),
                     dict(node="Judge", options=OPTIONS["Judge"], pick=2)]:
            with self.subTest(hint=hint), self.assertRaises(ValueError):
                self.send(hint=hint)

    def test_concept_quiz_does_not_pick_a_design(self):
        self.offer()
        lesson(self.folder, pause="Judge")
        self.assertFalse(loop(self.folder, {})["can_execute"])
        lesson(self.folder, explained="Judge")
        self.assertEqual(self.state, loop(self.folder, {}))
        self.assertNotIn("pick", self.state["hint"])
        self.assertFalse(self.state["decisions"])

    def test_partial_design_and_restart(self):
        design(self.folder, dict(version=1, field="ideal", value="정확한 기한"))
        design(self.folder, dict(version=2, confirm=True))
        self.state = loop(self.folder, {})
        self.offer()
        self.send(pick=2)
        self.send(adopt_hint=True)
        self.assertEqual(self.state["step"], "target")
        self.send(answers=self.answers)
        self.assertEqual(self.state["step"], "Edit")
        self.assertEqual(self.state["assisted"], ["Judge"])
        path = self.folder / "loop4me-private" / f"loop-{self.state['revision']}.json"
        self.assertEqual(json.loads(path.read_text()), self.state)

    def test_repeating_accepted_text_preserves_credit_but_rewriting_replaces_it(self):
        self.offer()
        self.send(pick=2)
        state = self.send(adopt_hint=True)
        self.send(decisions=state["decisions"])
        self.assertEqual(self.state["assisted"], ["Judge"])
        self.send(decisions={"Judge": "내가 직접 발송 전 기한을 대조한다"})
        self.assertNotIn("assisted", self.state)
