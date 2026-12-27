"""합성 강의 원고 윤문 모의 실행. 실제 작성 이력이나 모델 호출을 기록하지 않는다."""

import json

if __package__:
    from .criteria import IDENTITY, validate
    from .gate import judge
else:
    from criteria import IDENTITY, validate
    from gate import judge


ERROR = "입력과 최종 출력만으로 작성 과정을 입증할 수 있습니다."
CORRECTION = "입력과 최종 출력은 시작과 끝을 보여 줍니다. 작성 과정은 중간 기록이 있어야 확인할 수 있습니다."
PROTECTED = "저는 초안을 세 번 접었습니다. 네 번째에야 제 목소리가 들렸어요."
SOURCE = "시작과 끝에서 알 수 있는 범위를 설명하세요.\n\n" + PROTECTED
BEFORE = ERROR + "\n\n" + PROTECTED
CANDIDATE = CORRECTION + "\n\n여러 차례 수정한 뒤에야 자연스러워졌습니다."


def simulate(candidate=CANDIDATE):
    # 합성 참가자가 비교 전에 확정한 기준. 문장 검사는 이 예시의 정답표에 한정한다.
    checks = {
        "개념 교정": ("개선", "첫 문단이 합의한 정정문과 일치", ERROR,
                  lambda text: text.split("\n\n")[0] == CORRECTION),
        "과정 입증 단정 금지": ("금지", "오류 문장이 본문 어디에도 없음", ERROR,
                        lambda text: ERROR not in text),
        "보호 문단": ("유지", "둘째 문단 원문 일치", "저는 초안을 여러 번 접었습니다.",
                  lambda text: text.split("\n\n")[1:2] == [PROTECTED]),
    }
    rules = {}
    for name, (role, check, reject, _) in checks.items():
        rules[name] = dict(role=role, method="코드", evaluator="lecture_demo.py",
                           source="비교 B 본문", check=check, independent=False,
                           definition=check, evidence="문장 및 문단 대조", tolerance="편차 없음",
                           reject_example=reject)
    plan = dict(confirmed=True, rules=rules, tie="기존 유지", missing="보류")
    problem = validate(plan)
    if problem:
        raise ValueError(problem)

    results = {}
    for name, rule in rules.items():
        row = {key: rule[key] for key in IDENTITY}
        check_text = checks[name][-1]
        for side, text in (("before", BEFORE), ("after", candidate)):
            passed = check_text(text)
            row[side] = dict(passed=passed, 검사출력=f"{rule['check']} → {passed}")
        results[name] = row

    return {
        "구분": "합성 자료 모의 실행",
        "연습 A": "강의 도입부 초안 중 “" + ERROR + "”",
        "관측": "입력과 최종 출력만 있음. 중간 초안과 도구 반환 기록은 미확인.",
        "저자 피드백": "두 자료로 어떻게 썼는지까지 증명했다고 하면 안 돼요.",
        "코치 별도 제안": "도입부의 개인 경험도 짧게 줄여 볼까요?",
        "저자 결정": "축약은 거절합니다. 둘째 문단은 그대로 두세요.",
        "보호 문단": PROTECTED,
        "지시문 추가": "첫 문단에서 시작과 끝으로 알 수 있는 범위와 과정 확인에 필요한 기록을 구분하세요.",
        "동일 입력 B": SOURCE, "기존": BEFORE, "후보": candidate,
        "검사": results, "판정": judge(plan, {"results": results}, final=False),
    }


if __name__ == "__main__":
    print(json.dumps(simulate(), ensure_ascii=False, indent=2))
