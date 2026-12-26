"""Loopforme 온보딩과 업무 선택. 대화 내용은 저장하지 않는다."""

import json
import sys

if __package__:
    from .lesson import INTRO
else:
    from lesson import INTRO

WELCOME = (
    "안녕하세요! Loopforme 실습 코치예요. 오늘 루프 엔지니어링의 처음부터 끝까지 함께할게요.\n\n"
    "반복하는 업무 하나를 골라 AI와 일하는 절차를 설계하고, 직접 돌려 보면서 개선해요. "
    "마칠 때는 어떤 결정을 왜 내렸는지와 다음에도 쓸 실행 절차를 가져갈 수 있어요.\n\n"
    "**오늘의 순서**  강의(선택) → 이해 테스트 → 업무 선택 → 루프 설계 → 실행 → 개선 → 정리·저장\n\n"
    "① 짧은 강의부터 듣기\n"
    "② 강의를 건너뛰고 바로 테스트하기\n\n"
    "어느 쪽으로 시작할까요? 번호만 말씀해도 돼요."
)
WORK = (
    "**업무 선택**\n\n"
    "① 예전 AI 대화에서 다시 해 볼 업무 가져오기(Harvest)\n"
    "② 새 업무로 시작하기\n\n"
    "어느 쪽으로 실습할까요?"
)
FIELDS = (("request", "원래 요청"), ("result", "AI 결과"), ("edit", "사람이 고친 부분"))
QUIZZES = (
    (
        "메일을 더 짧게 만들되 마감일은 정확히 남기기로 했어요. "
        "새 방식의 메일은 짧아졌지만 날짜가 틀렸어요. 이번 수정은 어떻게 할까요?\n"
        "① 새 방식을 쓴다  ② 기존 방식을 유지한다",
        "2",
        "Gate에서는 반드시 지킬 조건과 개선할 항목을 따로 확인해요. "
        "채택 여부는 수정 전에 정한 조건을 적용해 판단해요.",
    ),
    (
        "문서 전체를 요청했는데 도구의 반환 기록에는 앞부분만 있어요. "
        "이 호출에서 실제로 가져온 범위는 무엇으로 확인할까요?\n"
        "① 도구 반환 기록  ② 도구에 보낸 요청",
        "1",
        "Trace에서 도구가 받은 요청과 실제 처리 결과는 각각 기록해요. "
        "중간에 오류가 나면 두 기록의 범위가 달라질 수 있어요.",
    ),
    (
        "결과에 근거 문장이 빠졌어요. 이유를 두고 ‘검색어가 너무 좁았다’는 의견이 나왔어요. "
        "어느 쪽이 추가로 검증할 가설인가요?\n"
        "① 근거 문장이 빠졌다  ② 검색어가 너무 좁았다",
        "2",
        "관측은 기록과 결과에서 확인한 사실이에요. "
        "가설은 그 사실이 왜 생겼는지 설명하는 주장이라 별도 검증이 필요해요.",
    ),
)


def intake(*, lesson=None, lecture_shown=False, attempt=0, answer=None, explain=False,
           passed=False, history=None, task="", excerpt="", request="", result="", edit="", confirmed=False):
    if lesson is None:
        return {"step": "onboarding", "message": WELCOME}
    if lesson not in ("learn", "skip"):
        raise ValueError("강의 여부를 확인하세요.")
    if type(attempt) is not int or not 0 <= attempt < len(QUIZZES):
        raise ValueError("이해 테스트 문제 번호를 확인하세요.")
    quiz, correct, explanation = QUIZZES[attempt]
    if passed is not True:
        if explain is True and answer is not None:
            raise ValueError("보충 설명과 답 확인은 한 번에 하나씩 진행하세요.")
        if answer is not None and answer not in ("1", "2"):
            raise ValueError("이해 테스트에서 실제로 고른 선택지를 확인하세요.")
        if answer == correct:
            return {"step": "work", "passed": True, "message": "맞아요. 이해 테스트를 통과했어요.\n\n" + WORK}
        if answer is not None:
            next_attempt = (attempt + 1) % len(QUIZZES)
            return {"step": "test", "attempt": next_attempt,
                    "message": "선택한 답은 문제의 조건과 맞지 않아요. 다른 문제로 확인해 볼게요.\n\n" +
                    QUIZZES[next_attempt][0]}
        message = "**이해 테스트**\n\n" + quiz
        if explain is True:
            message = explanation + "\n\n" + message
        elif lesson == "learn" and lecture_shown is not True and attempt == 0:
            message = "## 루프 엔지니어링 미니 강의\n\n" + INTRO + "\n\n" + message
            return {"step": "test", "attempt": attempt, "lecture_shown": True, "message": message}
        return {"step": "test", "attempt": attempt, "message": message}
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
