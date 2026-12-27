"""Loopforme. 첫 안내와 참가자가 직접 고른 지난 대화 발췌만 정리한다."""
import json
import sys

WELCOME = """Loopforme 실습을 시작할게요.
① 지난 대화로 시작하기
② 내 업무로 시작하기
③ 예시로 바로 해보기

번호나 하실 일을 바로 적어 주세요. 체크리스트는 제가 먼저 제안할게요."""
EXCERPT = """다시 해 달라고 했던 대목을 하나 골라 주세요.
민감한 정보를 가리고, 당시 요청과 그때 준 자료, 처음 받은 답을 붙여 주세요.
직접 고친 말이 있으면 함께 주세요. 없는 부분은 비워 두셔도 돼요."""
WORK = "반복하는 일과 평소 확인하는 내용을 한 문장으로 적어 주세요. 자료가 없으면 제가 작은 예를 만들어 볼게요."
FIELDS = (("request", "원래 요청"), ("input", "당시 입력"), ("base", "기존 지시·버전"),
          ("result", "처음 받은 답"), ("tools", "도구 요청과 반환"), ("edit", "내가 남긴 피드백"))
MISSING = ("", "미확인", "미정", "없음", "모름", "unknown")


def route(fit, confirmed=False):
    options = {
        "simple": "평소 하던 방식으로 한 번 실행하고 확인해 볼게요.",
        "keep": "현재 방식을 유지하고 잘된 근거와 다음에도 지킬 조건을 남길게요.",
        "case": "한 건에서 지시 한 곳만 바꿔 비교할게요.",
        "system": "다른 사례에서도 같은 지시가 도움이 되는지 확인하는 범위를 먼저 정할게요.",
    }
    if fit not in options:
        raise ValueError("simple, keep, case, system 중 하나를 지정하세요.")
    if confirmed is not True:
        return {"step":"fit", "message":"제가 제안한 범위에서 진행할까요?"}
    return {"step":fit, "message":options[fit], "needs_edit":fit in ("case", "system")}


MENU = {"1": ("process", "과정 검사"), "2": ("compare", "후보 비교"), "3": ("reuse", "재사용")}


def followup(choice=None):
    if str(choice) in MENU:
        mode, message = MENU[str(choice)]
        return {"step":"offer", "extension":mode, "message":message}
    return {"step":"done", "message":"기본 실습은 여기서 마칠게요."}


def intake(*, finished=False, choice=None, fit=None, lesson=None, completed=(), concept=None, action=None,
           history=None, task="", excerpt="", request="", input="", base="", result="", tools="", edit="", confirmed=False):
    if finished is True:
        return followup(choice)
    if fit is not None:
        return route(fit, confirmed)
    task = task.strip()
    task = task.removeprefix("$loopforme").removeprefix("/loopforme").strip()
    key = (str(choice) if choice is not None else task).strip().rstrip(".!。")
    past = ("1","①","지난 대화","지난 세션","지난 대화로","지난 대화로 시작하기","지난 대화로 시작할게요","① 지난 대화로 시작하기")
    own = ("2","②","내 일","내 업무","내 업무로","내 업무로 시작하기","내 업무로 시작할게요","② 내 업무로 시작하기")
    sample = ("3","③","예시","예시로","예시로 바로 해보기","③ 예시로 바로 해보기","예시로 바로 해볼게요")
    no_material = ("자료가 없어요","자료가 없습니다","자료 없음","기록이 없어요","자료는 없어요")
    # 발췌나 업무를 받기 전, 선택지 자체만 다음 메시지로 보낸 경우다.
    # 자료에 들어 있는 번호와 승인 뒤의 값으로는 경로를 바꾸지 않는다.
    no_record = not any(v.strip() for v in (excerpt, request, input, base, result, tools, edit))
    just_menu = key in past + own + sample and (choice is None or not task or task.rstrip(".!。") == key)
    if no_record and not confirmed and just_menu and history in ("yes", "none", "unknown", "skip"):
        history = None
    if history is None:
        if key in past or excerpt.strip():
            history = "yes"
        elif key in sample or (key in no_material and choice is None):
            history = "example"
        elif key in own and (task.strip().rstrip(".!。") in own + no_material or task in MISSING):
            return {"step":"task","message":WORK}
        elif key in MISSING or key == "시작":
            return {"step":"onboarding","message":WELCOME}
    if history == "example":
        if __package__:
            from .lap import sample_preview
        else:
            from lap import sample_preview
        return {"step":"prepare","message":sample_preview()["안내"]}
    if history == "yes":
        if not excerpt.strip():
            return {"step":"excerpt","message":EXCERPT}
        trace = {}
        for (field, title), value in zip(FIELDS, (request, input, base, result, tools, edit)):
            quote = value.strip()
            if quote and quote not in excerpt:
                raise ValueError(f"{field} 항목이 선택한 발췌에 없습니다.")
            trace[title] = quote or "미확인"
        if confirmed is not True:
            return {"step":"confirm", "message":"\n".join(f"{k} · {v}" for k,v in trace.items()), "trace":trace}
        return {"step":"prepare" if task not in MISSING else "task",
                "message":"지난번 작업의 흔적에서 개선할 것과 지킬 것을 하나씩 제안할게요.", "trace":trace}
    if history not in (None,"none","unknown","skip"):
        raise ValueError("history 값을 확인하세요.")
    if task in MISSING or task.rstrip(".!。") in own + no_material:
        return {"step":"task","message":WORK}
    if input.strip() or "자료가 없" in task or "자료는 없" in task:
        return {"step":"prepare","message":"지금 알려 주신 업무에 맞춰 입력과 두 기준을 먼저 제안할게요."}
    return {"step":"prepare","message":f"‘{task}’에 쓸 입력을 한 건만 주세요. 자료가 없으면 작은 예를 제안할게요."}


if __name__ == "__main__":
    try:
        print(json.dumps(intake(**json.load(sys.stdin)), ensure_ascii=False))
    except (ValueError, TypeError, AttributeError) as e:
        print(json.dumps({"step":"check","message":str(e)}, ensure_ascii=False))
        sys.exit(2)
