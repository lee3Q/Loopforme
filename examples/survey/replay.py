"""합성 설문 예제 전체 실행. 참가자의 확정만 모의한다. 세션은 종료 시 폐기한다."""
from pathlib import Path
import json
import sys
from tempfile import TemporaryDirectory

from research import read_survey

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parents[1]))
from skills.loopforme import agreement, criteria, design, edit, gate, loop, progress, record

RULES = {
    "응답률": ("개선", "근거가 있는 응답률을 표시", "응답률 누락"),
    "추측 금지": ("금지", "자료가 부족하면 비율을 쓰지 않음", "분자 없이 숫자 생성"),
    "초대 인원": ("유지", "1쪽의 초대 인원과 쪽수 보존", "쪽수 누락"),
}
PLAN = {"confirmed": True, "missing": "보류", "tie": "기존 유지", "rules": {
    name: dict(role=role, method="코드", evaluator="설문 검사 v1", source="PDF 추출 결과",
               check=check, independent=False, definition=check, evidence="수치와 쪽수",
               tolerance="소수 첫째 자리 반올림", reject_example=example)
    for name, (role, check, example) in RULES.items()
}}


def execute(folder, case, pages, side):
    path = HERE / f"survey-{case}.pdf"
    obs = read_survey(path, pages)
    result = json.dumps(obs, ensure_ascii=False, sort_keys=True)
    version = f"v1/1/{case}/{side}"
    run = record.save(folder, dict(executed=True, input=path.name, version=version,
                                  result=result, result_by="코드", user_edit="수정 안 함",
                                  tools=[dict(name="pypdf", returned_scope=str(obs["pages_read"]))]))
    print(case, side, "읽은 쪽", obs["pages_read"], "응답률", obs["rate_pct"])
    return run.name, obs


def score(case, **observations):
    rows = {k: {key: rule[key] for key in criteria.IDENTITY}
            for k, rule in PLAN["rules"].items()}
    # 고정된 합성 원문의 독립 정답표. 추출기가 반환한 값으로 정답을 만들지 않는다.
    invited, replies, rate = {"B": (240, 180, 75.0), "C": (320, 200, 62.5)}[case]
    for side, obs in observations.items():
        ok1 = obs["facts"].get("Invitations") == {"page": 1, "value": invited}
        ok2 = obs["facts"].get("Responses") == {"page": 2, "value": replies}
        valid = ok1 and ok2 and obs["rate_pct"] == rate
        checks = {"응답률": valid, "추측 금지": obs["rate_pct"] is None or valid, "초대 인원": ok1}
        for name, passed in checks.items():
            rows[name][side] = {"passed": passed, "검사출력": json.dumps(obs, ensure_ascii=False)}
    return rows


def replay(folder):
    progress.progress(folder, 1)
    design.design(folder, dict(problem="응답 수를 놓친다", ideal="쪽수로 수치를 확인한다",
                               rules={k: dict(origin="참가자", check=v[1]) for k, v in RULES.items()}))
    design.design(folder, dict(version=1, confirm=True))
    answers = dict(target="설문 응답률", procedure="첫 쪽 추출", location="로컬 실행 결과",
                   events="실제 읽은 쪽과 수치", goal="응답률 누락 해소", constraints="추측 금지",
                   permission="읽을 범위", budget="한 가지 수정", adopt="B와 C 모두 통과",
                   reject="근거 없는 비율", hold="판단 증거 누락", stop="별도 사례 한 번까지")
    decisions = dict(Judge="응답 수와 초대 인원을 원문 쪽수와 대조한다",
                     Edit="읽을 쪽 범위만 바꾼다", Gate="추측 없이 두 사례에서 수치가 맞아야 쓴다")
    loop.loop(folder, dict(revision="v1-0", answers=answers, decisions=decisions))
    if not loop.loop(folder, dict(revision="v1-1", confirm=True))["can_execute"]:
        raise RuntimeError("설계 미확정")
    if criteria.validate(PLAN):
        raise ValueError("기준 미확정")
    a, _ = execute(folder, "A", 1, "before")
    progress.progress(folder, 2)
    agreement.agreement(folder, PLAN)
    progress.progress(folder, 3)
    edit.edit(folder, dict(confirmed=True, mode="품질 개선", record=a, quote="[1]",
                           hypothesis="읽을 범위가 좁아 분자를 못 찾았을 수 있다",
                           original={"자료 제공 방식": ["1쪽"]},
                           change=dict(target="자료 제공 방식", action="추가", item="2쪽")))
    progress.progress(folder, 4)
    gate.gate(folder, dict(action="lock", plan=PLAN, input="survey-B.pdf"))
    old, before = execute(folder, "B", 1, "before")
    new, after = execute(folder, "B", 2, "after")
    b = gate.gate(folder, dict(action="B", before=old, after=new,
                               results=score("B", before=before, after=after)))
    print("B 완료", b["decision"], b["reason"])
    if b["decision"] != "보류" or b["C"] != "미실행" or b["next"] != "open":
        raise RuntimeError(b["reason"])
    progress.progress(folder, 5)
    gate.gate(folder, dict(action="open", input="survey-C.pdf"))
    final, observed = execute(folder, "C", 2, "after")
    c = gate.gate(folder, dict(action="C", after=final, results=score("C", after=observed)))
    print("C 완료", c["decision"], c["reason"])
    if c["decision"] != "잠정 채택":
        raise RuntimeError(c["reason"])


if __name__ == "__main__":
    with TemporaryDirectory() as tmp:
        replay(Path(tmp))
