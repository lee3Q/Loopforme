"""공통 합성 참가자. 실제 확인과 구분해 테스트에서만 사용한다."""
from skills.loopforme.agreement import agreement
from skills.loopforme.design import design
from skills.loopforme.loop import loop


def mock_decisions():
    return dict(Judge="원래 요청과 결과에서 누락을 대조한다", Edit="한 항목만 바꾼다",
                Gate="누락이 줄고 제목과 약속이 유지되면 새 사례에서 확인한다")


def mock_plan():
    rules = {}
    for name, check in [("개선", "누락 감소"), ("유지", "제목 유지"), ("금지", "약속 없음")]:
        rules[name] = dict(check=check, role=name, independent=False, method="사람",
                           evaluator="참가자", source="결과", definition=check,
                           evidence="본문", tolerance="정확히", reject_example=check+" 실패")
    return dict(confirmed=True, tie="기존 유지", missing="보류", rules=rules)


def confirm_design(folder, plan=None):
    plan = plan or mock_plan()
    design(folder, dict(problem="누락", ideal="정확한 결과", rules={
        name: dict(origin="참가자", check=rule["check"])
        for name, rule in plan["rules"].items()}))
    design(folder, dict(version=1, confirm=True))
    answers = dict(target="합성 입력", procedure="기존 절차", location="개인 폴더",
                   events="실제 결과와 수정", goal="누락 개선", constraints="허구 금지",
                   permission="한 항목", budget="10분", adopt="B와 C 통과",
                   reject="필수 실패", hold="증거 부족", stop="한 번 비교")
    loop(folder, dict(revision="v1-0", answers=answers, decisions=mock_decisions()))
    loop(folder, dict(revision="v1-1", confirm=True))
    return plan
