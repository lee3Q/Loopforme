"""Loopforme 온보딩과 업무 선택. 대화 내용은 저장하지 않는다."""

import json
import sys

WELCOME = '안녕하세요! Loopforme 실습 코치예요. 준비됐어요. 시작할 때 업무 한 건만 알려 주세요.\n제가 비교 기준을 설계하고, 한 곳만 바꿔 실행한 뒤 개선됐는지 함께 볼게요.\n\n① 직접 고른 이전 대화 발췌 가져오기(Harvest)\n② 새 업무로 시작하기\n③ 예시로 바로 해보기\n\n어떤 일로 한 바퀴 돌려 볼까요?'
FIELDS = (("request", "원래 요청"), ("result", "AI 결과"), ("edit", "사람이 고친 부분"))


def route(fit, confirmed=False):
    """코치가 해석한 제안을 사용자 확인 없이 결정으로 처리하지 않는다."""
    options = {
        "simple": "매번 같은 규칙이라면 한 번 실행하고 검사하면 돼요. 실제 예시 한 건으로 확인해 볼게요.",
        "keep": "현재 방식을 유지합니다. 잘된 근거와 다음에도 지킬 조건을 남길게요.",
        "case": "이번 결과를 고칩니다. 같은 입력에서 무엇이 나아져야 하나요?",
        "system": "다음에도 쓸 절차를 고칩니다. 예전부터 잘되던 일 하나를 꼽는다면 어떤 건가요?",
    }
    if fit not in options:
        raise ValueError("simple, keep, case, system 중 하나를 지정하세요.")
    if confirmed is not True:
        return {"step":"fit", "message":"이 업무에서는 결과를 보면서 무엇을 다시 판단하시나요?"}
    return {"step":fit, "message":options[fit], "needs_edit":fit in ("case", "system")}


MENU = {
    "1": ("process", "과정 검사 · 꼭 거쳐야 할 단계 하나를 찾아요."),
    "2": ("compare", "후보 비교 · 다른 장점을 가진 방법 하나를 더 비교해요."),
    "3": ("reuse", "재사용 · 다음에도 쓸 규칙 한 줄을 다른 사례로 확인해요."),
}


def followup(choice=None):
    """기본 완료 후에만 호출. 선택은 실행이나 쓰기 승인이 아니다."""
    if choice is None:
        return {"step": "done", "message": "기본 실습은 여기서 끝이에요. 더 해보고 싶을 때만 하나를 골라 주세요.\n"
                + "\n".join(f"{k}. {v[1]}" for k, v in MENU.items())}
    if str(choice) in MENU:
        mode, message = MENU[str(choice)]
        return {"step": "offer", "extension": mode, "message": message}
    return {"step": "done", "message": "여기서 마칠게요."}


def intake(*, finished=False, choice=None, fit=None, lesson=None, completed=(), concept=None, action=None, history=None, task="",
           excerpt="", request="", result="", edit="", confirmed=False):
    if finished is True:
        return followup(choice)
    if history == "example":
        return {"step": "prepare", "message": "가상 회의록으로 해볼게요. ‘화요일 출시를 제안했다. 금요일에 다시 논의하기로 했다.’ 제안을 확정으로 쓰지 않고 다음 논의 날짜를 남기는 요약을 만들어 볼까요?"}
    if fit is not None:
        return route(fit, confirmed)
    missing = ("", "미확인", "미정", "없음", "모름", "unknown")
    if history is None:
        if task.strip() not in missing:
            return {"step": "prepare", "message": ("안녕하세요! Loopforme 실습 코치예요. 실제 업무 한 건을 설계하고 실행한 뒤 개선해 봐요.\n\n"
                    f"‘{task.strip()}’에서 어떤 결과가 나오면 그대로 쓸 수 있을까요?")}
        return {"step": "onboarding", "message": WELCOME}
    if history == "yes":
        if not excerpt.strip():
            return {"step": "excerpt", "message": "민감정보를 지우고 사용할 대화 부분만 골라 주시겠어요?"}
        lines = []
        for (key, label), value in zip(FIELDS, (request, result, edit)):
            quote = value.strip()
            if quote and quote not in excerpt:
                raise ValueError(f"{key} 항목의 원문을 선택한 발췌에서 확인하세요.")
            lines.append(f"{label} · {quote or '미확인'}")
        if confirmed is not True:
            lines.append("이 정리가 맞나요?")
            return {"step": "confirm", "message": "\n".join(lines)}
    elif history not in ("none", "unknown", "skip"):
        raise ValueError("history 값을 확인하세요.")

    if task.strip() in ("", "미확인", "미정", "없음", "모름", "unknown"):
        return {"step": "task", "message": "어떤 업무를 이렇게 반복해 보고 싶으세요? 아직 떠오르지 않으면 최근 두 번 설명한 일이나 직접 고친 결과를 떠올려 보세요."}
    if history == "yes":
        return {"step": "prepare", "message":
                "방금 확인한 대화는 지난번 작업의 흔적(Trace)이에요. "
                "이번에는 어떤 결과가 나오면 직접 고치지 않고 쓸 수 있을까요?"}
    return {"step": "prepare", "message":
            f"‘{task.strip()}’에서 어떤 결과가 나오면 그대로 쓸 수 있을까요?"}


if __name__ == "__main__":
    print(json.dumps(intake(**json.load(sys.stdin)), ensure_ascii=False))
