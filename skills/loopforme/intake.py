"""Loopforme 온보딩과 업무 선택. 대화 내용은 저장하지 않는다."""

import json
import sys

if __package__:
    from .lesson import REVIEW, review_prompt
else:
    from lesson import REVIEW, review_prompt

WELCOME = (
    "안녕하세요! Loopforme 실습 코치예요. 오늘 루프 엔지니어링의 처음부터 끝까지 함께할게요.\n\n"
    "강의에서 다룬 개념을 복습한 뒤, 반복 업무 하나의 루프를 설계하고 직접 돌려 봐요.\n\n"
    "**오늘의 순서**  개념 복습 → 업무 선택 → 루프 설계 → 실행 → 개선 → 정리·저장\n\n"
    "① 핵심을 보고 한 문장으로 복습하기\n"
    "② 바로 한 문장으로 복습하기\n\n"
    "각 개념에서 답하거나 ‘이 개념 건너뛰기’라고 말할 수 있어요.\n\n"
    "어느 쪽으로 시작할까요? 번호만 말씀해도 돼요."
)
WORK = (
    "**업무 선택**\n\n"
    "① 예전 AI 대화에서 다시 해 볼 업무 가져오기(Harvest)\n"
    "② 새 업무로 시작하기\n\n"
    "어느 쪽으로 실습할까요?"
)
FIELDS = (("request", "원래 요청"), ("result", "AI 결과"), ("edit", "사람이 고친 부분"))
ORDER = tuple(REVIEW)


def intake(*, lesson=None, completed=(), concept=None, action=None, history=None, task="",
           excerpt="", request="", result="", edit="", confirmed=False):
    if lesson is None:
        return {"step": "onboarding", "message": WELCOME}
    if lesson not in ("learn", "skip"):
        raise ValueError("복습 방식을 먼저 선택하세요.")
    if (not isinstance(completed, (list, tuple)) or len(completed) > len(ORDER)
            or any(status not in ("understood", "skipped") for status in completed)):
        raise ValueError("확인하거나 건너뛴 개념의 순서를 확인하세요.")
    completed = list(completed)
    if action not in (None, "understood", "skip", "explain", "retry"):
        raise ValueError("현재 개념에서 할 행동을 확인하세요.")
    if action is not None and (len(completed) == len(ORDER) or concept != ORDER[len(completed)]):
        raise ValueError("지금 대기 중인 개념을 지정하세요.")
    if action == "understood":
        completed.append("understood")
    elif action == "skip":
        completed.append("skipped")

    if len(completed) < len(ORDER):
        concept = ORDER[len(completed)]
        label, summary, check, supplement = REVIEW[concept]
        sections = [f"**{len(completed) + 1}/{len(ORDER)} · {label}({concept})**"]
        if action == "explain":
            sections.append(supplement)
        elif lesson == "learn" and action != "retry":
            sections.append(summary)
        sections.append(review_prompt(concept))
        return {"step": "concept", "concept": concept, "completed": completed,
                "message": "\n\n".join(sections), "check": check}

    if action in ("understood", "skip"):
        return {"step": "work", "completed": completed, "message": WORK}
    if history is None:
        return {"step": "work", "message": WORK}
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
