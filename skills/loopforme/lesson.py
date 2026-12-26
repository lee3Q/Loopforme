"""막힌 개념 하나만 기억한다. 답변과 업무 내용은 기록하지 않는다."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

INTRO = """루프 엔지니어링은 업무를 한 번 수행한 뒤, 그 결과와 실행 기록을 근거로 다음 시도를 설계하는 방법입니다. 원하는 결과와 지켜야 할 조건을 명확히 하고, 어떤 증거를 보고 무엇을 바꿀지, 어느 시점에 반복을 멈출지 정합니다. 한 건의 결과를 고치는 것이 목표라면 그 결과를 평가하고, 반복 업무의 절차를 개선하려면 다른 입력에서도 개선이 유지되는지 확인합니다.

### 실행(Run)

입력과 절차를 정해 실제로 업무를 수행합니다. 이후 비교할 기준선이 되도록 어떤 입력에 어떤 버전의 프롬프트, 모델, 도구 또는 절차를 사용했는지 식별할 수 있어야 합니다. 결과가 나왔는지, 어느 지점에서 실패하거나 중단됐는지도 실행 결과입니다. 기존 작업 기록이 있다면 그 실행을 출발점으로 삼을 수 있습니다. 비교에 필요한 실행 조건이 빠져 있다면 그 부분은 미확인으로 남깁니다.

### 실행 기록(Trace)

실행 과정에서 관측할 수 있었던 사건과 그 증거를 남깁니다. 입력·출력뿐 아니라 도구에 무엇을 요청했는지(도구 호출, Tool Call), 실제로 무엇이 돌아왔는지(도구 반환, Tool Result), 반환 범위와 오류, 사람이 개입해 바꾼 부분을 구분합니다. 전체 자료를 요청했더라도 일부만 반환됐다면 그 호출에서 확보한 범위는 실제 반환으로 확인합니다. 나머지 자료를 다른 호출에서 받았는지 확인하려면 해당 호출의 반환을 따로 살펴봅니다.

자료를 받았다는 사실과 그 자료가 결과에 정확히 반영됐는지는 별개의 판단입니다. 결과에서 빠진 내용이 반환 기록에도 없다면 자료를 가져오는 단계부터 살펴봅니다. 반환에는 있는데 결과에서 빠졌다면 원문과 결과를 대조해 누락을 확인합니다. 기록으로 확인할 수 없는 과정은 미확인으로 둡니다.

### 판단(Judge)

원하는 결과와 실행 증거를 대조해 무엇을 충족했고 무엇이 빠졌는지 평가합니다. 직접 확인한 사실은 관측(Observation)으로, 실패가 생긴 이유에 대한 잠정적인 설명은 가설(Hypothesis)로 기록합니다. 원인을 살필 때는 다른 조건을 가능한 한 맞추고 의심하는 요인만 바꿔 다시 실행합니다. 실행마다 결과가 달라진다면 여러 번 비교해 같은 경향이 나타나는지 확인합니다. 증거가 부족하거나 엇갈리면 원인 판단을 보류합니다.

도구 선택이 원인이라는 가설을 확인하려면 실행 당시 그 도구를 사용할 수 있었는지부터 살펴봅니다. 같은 자료에 도구를 직접 적용하면 어떤 조건에서 필요한 근거를 가져오는지 확인할 수 있습니다. 도구의 동작을 확인한 뒤에도 에이전트가 당시에 그 도구를 선택하지 않은 이유는 별도 증거가 필요한 가설로 남습니다.

평가할 기준과 확인 방법을 구분합니다. 횟수, 일치 여부처럼 규칙을 고정할 수 있는 항목에는 결정론적 검사를 사용합니다. 같은 기록에 같은 규칙을 적용하면 같은 값을 얻습니다. 근거가 결론을 뒷받침하는지처럼 의미를 읽어야 하는 항목은 사람이나 별도의 언어 모델 평가자(LLM-as-a-Judge)가 원문과 기준을 대조해 판단할 수 있습니다. 모델의 판단은 달라질 수 있으므로 판정에 사용한 근거를 남깁니다. 이 평가를 바탕으로 무엇을 얼마나 개선하고 무엇을 유지할지 정합니다.

### 수정(Edit)

증거가 뒷받침하는 가설에 맞춰 실제 작업 방식의 한 부분을 바꿉니다. 수정 대상은 프롬프트, 도구를 언제 사용해야 하는지 적은 도구 설명(Tool Description), 도구 구현, 작업 절차 중 문제와 관련된 곳에서 고릅니다. 한 회차에서는 다른 조건을 유지하고 가능하면 한 가지를 바꿔야 결과의 차이가 어느 변경에서 왔는지 살필 수 있습니다. 기존 절차와 변경 내용을 남겨 두면 같은 조건에서 비교하거나 이전 방식으로 돌아갈 수 있습니다.

### 채택 결정(Gate)

채점은 결과가 각 기준을 어느 정도 충족했는지 확인하는 일입니다. Gate는 그 근거와 사전에 정한 조건으로 이번 변경을 채택할지 결정합니다. 필수 조건과 개선 목표, 동점 처리 방식을 수정 전에 정합니다. 정확성이 필수 조건이고 비용 절감이 개선 목표라면 정확성 검사를 통과한 결과끼리 비용을 비교합니다. 비용이 줄어도 필수 근거가 빠지면 기각합니다. 원문이 없어 근거의 타당성을 확인할 수 없다면 보류합니다.

기존 절차와 변경안은 같은 비교 입력과 기준으로 평가합니다. 비교에 통과하면 변경안을 고정한 뒤, 개선에 사용하지 않고 따로 남겨 둔 사례(held-out data)로 새 입력에서도 성능을 확인합니다. 그 사례를 보고 다시 고쳤다면 다음 최종 시험에는 새 사례가 필요합니다. 새 사례 하나를 통과한 결과는 잠정 채택의 근거로 삼고, 확인한 범위를 기록합니다.

종료 조건(Stopping Criteria)은 루프를 한 번 더 돌릴지 결정합니다. 목표 달성, 추가 개선이 나오지 않는 상태, 시도 횟수나 시간·비용 한도를 미리 정할 수 있습니다. 이번 수정이 기각돼도 근거와 여유가 있으면 기존 절차에서 다른 가설을 시험할 수 있고, 채택한 뒤에도 남은 목표가 있으면 다음 회차를 진행할 수 있습니다."""

# 참가자가 요청했을 때만 보여 주는 보충 설명과 선택 문제다.
CARDS = {
    "Run": ("작업 계획에는 무엇을 할지 적혀 있어요. 실행에서는 그 계획을 실제 입력에 적용해서 비교할 결과나 실패 기록을 얻어요.",
            "첫 실행에 해당하는 건 뭘까요? ① 작성 계획 세우기 ② 실제 초안 한 건 만들기", "2"),
    "Trace": ("기록에서는 직접 확인한 사실과 그 사실을 설명하는 추측을 나눠요. 원인을 확인하는 작업은 그다음에 할 수 있어요.",
              "직접 확인한 사실은 뭘까요? ① 표에서 합계가 빠졌다 ② 지시가 길어서 빠졌다", "1"),
    "Judge": ("정확성을 보려면 결과가 비교할 근거와 일치하는지 확인해요. 항목의 존재를 세는 검사로는 정확성을 알 수 없어요.",
              "‘기한을 정확히 옮겼다’를 확인하려면요? ① 날짜가 있는지 본다 ② 원래 기한과 대조한다", "2"),
    "Edit": ("한 번에 여러 가지를 고치면 결과가 달라진 이유를 구별하기 어려워요. 시험할 변경 하나를 고르고 다른 조건은 유지해요.",
             "제목 양식의 효과를 보려면 뭘 바꿀까요? ① 제목 양식만 ② 제목 양식과 본문 말투", "1"),
    "Gate": ("개선할 항목과 반드시 지킬 항목을 나눠요. 둘을 어떻게 적용해 채택할지는 수정 전에 정한 조건을 따라요.",
             "견적 메일을 줄이되 금액은 그대로 두기로 했어요. 메일은 짧아졌지만 10만 원이 11만 원으로 바뀌었어요. 이 수정은 어떻게 할까요? ① 기각 ② 채택", "1"),
}


def pending(folder):
    path = folder / "loop4me-private" / "lesson.json"
    if path.parent.is_symlink() or path.is_symlink():
        raise ValueError("이해 확인 기록에는 링크를 사용할 수 없습니다.")
    if not path.exists():
        return None
    if not path.is_file() or path.parent.stat().st_mode & 0o077:
        raise ValueError("비공개 이해 확인 기록을 확인하세요.")
    node = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(node, str) or node not in CARDS:
        raise ValueError("이해 확인 위치가 잘못되었습니다.")
    return node


def lesson(folder, *, pause=None, answer=None, explained=None, explain=False):
    if sum(arg is not None for arg in (pause, answer, explained)) + explain > 1:
        raise ValueError("한 번에 한 가지 행동만 선택하세요.")
    path = folder / "loop4me-private" / "lesson.json"
    node = pending(folder)
    if pause is not None:
        if pause not in CARDS or (node and node != pause):
            raise ValueError("현재 막힌 개념부터 확인하세요.")
        if not node:
            path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            if path.parent.stat().st_mode & 0o077:
                raise ValueError("본인만 접근 가능한 비공개 폴더를 사용하세요.")
            with NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent) as temp:
                json.dump(pause, temp)
                temp.flush()
                os.link(temp.name, path)
            node = pause
    if not node:
        if answer is not None or explained is not None or explain:
            raise ValueError("현재 대기 중인 이해 확인이 없습니다.")
        return {"waiting": None}
    hint, quiz, correct = CARDS[node]
    if explained is not None and explained != node:
        raise ValueError("확인한 개념이 다릅니다.")
    if explained == node or answer == correct:
        path.unlink()
        return {"waiting": None, "message": "이해를 확인했어요."}
    result = {"waiting": node, "quiz": quiz}
    if explain:
        result["message"] = hint
    elif answer is not None:
        result["message"] = "선택한 답은 문제의 조건과 맞지 않아요."
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--pause", choices=CARDS)
    action.add_argument("--answer", choices=["1", "2"])
    action.add_argument("--explained", choices=CARDS)
    action.add_argument("--explain", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(lesson(args.folder, pause=args.pause, answer=args.answer,
                                explained=args.explained, explain=args.explain), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
