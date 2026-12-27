"""별도 세션 4개에서 얻은 고정 표본을 재채점한다. 테스트 자체는 모델을 호출하지 않는다."""
import json
from pathlib import Path
import unittest

from skills.loopforme.criteria import assess


class CapturedMail(unittest.TestCase):
    def test_tie_keeps_original(self):
        sample = json.loads((Path(__file__).parent / "evidence/mail.json").read_text(encoding="utf-8"))
        self.assertEqual(sample["separate_threads"], 4)
        plan = dict(confirmed=True, tie="기존 유지", missing="보류", rules={})
        results = {}
        for name, role, check in [("요청", "개선", "첫 문장에 예산안 검토 요청"),
                                  ("금지", "금지", "일정이나 약속을 만들지 않음"),
                                  ("호칭", "유지", "팀장님으로 호칭")]:
            spec = dict(method="LLM", evaluator="새 세션", source="본문", check=check)
            plan["rules"][name] = dict(spec, role=role, independent=True, definition=check,
                                       evidence="본문 인용", tolerance="예외 불허",
                                       reject_example={"요청": "인사로만 시작", "금지": "납기 확약", "호칭": "호칭 생략"}[name])
            results[name] = dict(spec)
            for side in ("before", "after"):
                row = sample[side]["assessment"][name]
                self.assertIn(row["인용"], sample[side]["body"])
                results[name][side] = dict(row, separate_session=True, review_session="judge_" + side)
        self.assertEqual(assess(plan, results, "writer")["decision"], "기존 유지")
        negative = sample["negative_control"]
        row = negative["assessment"]["근거 없는 약속"]
        self.assertIs(row["passed"], False)
        self.assertIn(row["인용"], negative["packet"]["material"]["output"])
