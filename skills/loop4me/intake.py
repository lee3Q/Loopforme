"""Loop4me 실습 시작 분기. 대화 내용은 저장하지 않는다."""

import json
import sys

if __package__:
    from .lesson import INTRO
else:
    from lesson import INTRO

FIRST = "다시 해보고 싶은 업무를 AI와 진행한 대화가 있나요?"
FIELDS = (("request", "원래 요청"), ("result", "AI 결과"), ("edit", "사람이 고친 부분"))


def intake(history=None, task="", excerpt="", request="", result="", edit="", confirmed=False, introduced=False):
    if history is None:
        return {"step": "history", "message": FIRST}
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

    intro = "" if introduced is True else INTRO + "\n\n"
    if task.strip() in ("", "미확인", "미정", "없음", "모름", "unknown"):
        return {"step": "task", "message": intro + "어떤 업무를 이렇게 반복해 보고 싶으세요? 아직 떠오르지 않으면 최근 두 번 설명한 일이나 직접 고친 결과를 떠올려 보세요."}
    if history == "yes":
        return {"step": "prepare", "message": intro +
                "방금 확인한 대화는 지난번 작업의 흔적(Trace)이에요. "
                "이번에는 어떤 결과가 나오면 직접 고치지 않고 쓸 수 있을까요?"}
    return {"step": "prepare", "message": intro + f"‘{task.strip()}’에서 첫 번째로 해 볼 한 건은 뭘까요?"}


if __name__ == "__main__":
    print(json.dumps(intake(**json.load(sys.stdin)), ensure_ascii=False))
