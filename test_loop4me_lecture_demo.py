import unittest

from skills.loopforme.lecture_demo import BEFORE, CORRECTION, ERROR, PROTECTED, simulate


class LectureDemoTest(unittest.TestCase):
    def test_evidence_and_authorship(self):
        demo = simulate()
        self.assertIn(ERROR, demo["연습 A"])
        self.assertIn("미확인", demo["관측"])
        self.assertIn("증명", demo["저자 피드백"])
        self.assertIn("줄여", demo["코치 별도 제안"])
        self.assertIn("거절", demo["저자 결정"])
        for key in ("동일 입력 B", "기존"):
            self.assertEqual(demo[key].split("\n\n")[1], demo["보호 문단"])

    def test_only_protection_fails_after_correction(self):
        demo = simulate()
        self.assertIn("중간 기록", demo["후보"])
        self.assertNotIn(ERROR, demo["후보"])
        for name, row in demo["검사"].items():
            self.assertEqual(row["before"]["passed"], name == "보호 문단")
            self.assertEqual(row["after"]["passed"], name != "보호 문단")
        self.assertEqual(demo["판정"]["decision"], "기각")
        self.assertEqual(demo["판정"]["items"], ["보호 문단"])

    def test_controls(self):
        fixed = CORRECTION + "\n\n" + PROTECTED
        self.assertEqual(simulate(fixed)["판정"]["decision"], "조건 충족")
        for changed in (fixed[:-1] + "!", CORRECTION, fixed + " 덧붙임"):
            with self.subTest(changed=changed):
                report = simulate(changed)["판정"]
                self.assertEqual(report["decision"], "기각")
                self.assertEqual(report["items"], ["보호 문단"])
        self.assertEqual(simulate(BEFORE)["판정"]["items"], ["과정 입증 단정 금지"])
