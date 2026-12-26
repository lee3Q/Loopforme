"""막힌 개념 하나만 기억한다. 답변과 업무 내용은 기록하지 않는다."""
import argparse
import json
import os
from pathlib import Path
from tempfile import NamedTemporaryFile

THEORY = {
    "Run": ("실행", """루프는 한 번 실행한 결과와 기록을 근거로 다음 시도를 설계하는 방식입니다. Run에서 입력과 절차를 정해 실제로 업무를 수행합니다. 이후 비교할 기준선이 되도록 어떤 입력에 어떤 버전의 프롬프트, 모델, 도구 또는 절차를 사용했는지 식별할 수 있어야 합니다. 결과가 나왔는지, 어느 지점에서 실패하거나 중단됐는지도 실행 결과입니다. 기존 작업 기록이 있다면 그 실행을 출발점으로 삼을 수 있습니다. 비교에 필요한 실행 조건이 빠져 있다면 그 부분은 미확인으로 남깁니다."""),
    "Trace": ("실행 기록", """실행 과정에서 관측할 수 있었던 사건과 그 증거를 남깁니다. 입력·출력뿐 아니라 도구에 무엇을 요청했는지(도구 호출, Tool Call), 실제로 무엇이 돌아왔는지(도구 반환, Tool Result), 반환 범위와 오류, 사람이 개입해 바꾼 부분을 구분합니다. 전체 자료를 요청했더라도 일부만 반환됐다면 그 호출에서 확보한 범위는 실제 반환으로 확인합니다. 나머지 자료를 다른 호출에서 받았는지 확인하려면 해당 호출의 반환을 따로 살펴봅니다.

자료를 받았다는 사실과 그 자료가 결과에 정확히 반영됐는지는 별개의 판단입니다. 결과에서 빠진 내용이 반환 기록에도 없다면 자료를 가져오는 단계부터 살펴봅니다. 반환에는 있는데 결과에서 빠졌다면 원문과 결과를 대조해 누락을 확인합니다. 기록으로 확인할 수 없는 과정은 미확인으로 둡니다."""),
    "Judge": ("판단", """원하는 결과와 실행 증거를 대조해 무엇을 충족했고 무엇이 빠졌는지 평가합니다. 직접 확인한 사실은 관측(Observation)으로, 실패가 생긴 이유에 대한 잠정적인 설명은 가설(Hypothesis)로 기록합니다. 원인을 살필 때는 다른 조건을 가능한 한 맞추고 의심하는 요인만 바꿔 다시 실행합니다. 실행마다 결과가 달라진다면 여러 번 비교해 같은 경향이 나타나는지 확인합니다. 증거가 부족하거나 엇갈리면 원인 판단을 보류합니다.

도구 선택이 원인이라는 가설을 확인하려면 실행 당시 그 도구를 사용할 수 있었는지부터 살펴봅니다. 같은 자료에 도구를 직접 적용하면 어떤 조건에서 필요한 근거를 가져오는지 확인할 수 있습니다. 도구의 동작을 확인한 뒤에도 에이전트가 당시에 그 도구를 선택하지 않은 이유는 별도 증거가 필요한 가설로 남습니다.

평가할 기준과 확인 방법을 구분합니다. 횟수, 일치 여부처럼 규칙을 고정할 수 있는 항목에는 결정론적 검사를 사용합니다. 같은 기록에 같은 규칙을 적용하면 같은 값을 얻습니다. 근거가 결론을 뒷받침하는지처럼 의미를 읽어야 하는 항목은 사람이나 별도의 언어 모델 평가자(LLM-as-a-Judge)가 원문과 기준을 대조해 판단할 수 있습니다. 모델의 판단은 달라질 수 있으므로 판정에 사용한 근거를 남깁니다. 이 평가를 바탕으로 무엇을 얼마나 개선하고 무엇을 유지할지 정합니다."""),
    "Edit": ("수정", """증거가 뒷받침하는 가설에 맞춰 실제 작업 방식의 한 부분을 바꿉니다. 수정 대상은 프롬프트, 도구를 언제 사용해야 하는지 적은 도구 설명(Tool Description), 도구 구현, 작업 절차 중 문제와 관련된 곳에서 고릅니다. 한 회차에서는 다른 조건을 유지하고 가능하면 한 가지를 바꿔야 결과의 차이가 어느 변경에서 왔는지 살필 수 있습니다. 기존 절차와 변경 내용을 남겨 두면 같은 조건에서 비교하거나 이전 방식으로 돌아갈 수 있습니다."""),
    "Gate": ("채택 결정", """채점은 결과가 각 기준을 어느 정도 충족했는지 확인하는 일입니다. Gate는 그 근거와 사전에 정한 조건으로 이번 변경을 채택할지 결정합니다. 필수 조건과 개선 목표, 동점 처리 방식을 수정 전에 정합니다. 정확성이 필수 조건이고 비용 절감이 개선 목표라면 정확성 검사를 통과한 결과끼리 비용을 비교합니다. 비용이 줄어도 필수 근거가 빠지면 기각합니다. 원문이 없어 근거의 타당성을 확인할 수 없다면 보류합니다.

기존 절차와 변경안은 같은 비교 입력과 기준으로 평가합니다. 한 건의 결과를 고치는 것이 목표라면 그 결과를 평가합니다. 반복할 절차의 개선을 확인하려면 비교에 통과한 변경안을 고정하고, 개선에 사용하지 않고 따로 남겨 둔 사례(held-out data)로 새 입력에서도 성능을 확인합니다. 그 사례를 보고 다시 고쳤다면 다음 최종 시험에는 새 사례가 필요합니다. 새 사례 하나를 통과한 결과는 잠정 채택의 근거로 삼고, 확인한 범위를 기록합니다.

종료 조건(Stopping Criteria)은 루프를 한 번 더 돌릴지 결정합니다. 목표 달성, 추가 개선이 나오지 않는 상태, 시도 횟수나 시간·비용 한도를 미리 정할 수 있습니다. 이번 수정이 기각돼도 근거와 여유가 있으면 기존 절차에서 다른 가설을 시험할 수 있고, 채택한 뒤에도 남은 목표가 있으면 다음 회차를 진행할 수 있습니다."""),
}

# 질문, 코치가 확인할 핵심, 요청 시 보여 줄 보충 설명.
CHECKS = {
    "Run": (
        "계획을 세운 것과 실제로 Run을 한 것을 어떻게 구분하겠어요?",
        "실제 입력에 작업 절차를 적용한 시도가 있었는지 말한다. 결과나 오류 기록을 들어도 된다.",
        "정해 둔 절차를 실제 입력에 적용하는 것이 실행이에요. 작업 도중 실패했더라도 실행을 시도한 것이고, 비교할 흔적이 남을 수 있어요.",
    ),
    "Trace": (
        "도구에 요청한 범위와 실제로 받은 범위가 다를 때, 확보한 자료는 무엇을 보고 확인하겠어요?",
        "도구가 실제로 반환한 기록이나 반환 범위를 확인한다고 답한다. 요청으로 반환 여부를 추정하지 않는다.",
        "호출 기록은 도구에 건넨 요청을, 반환 기록은 도구가 보내 온 자료와 오류를 보여 줘요. 가져온 범위를 판단할 때는 후자를 봐요.",
    ),
    "Judge": (
        "결과에서 누락을 발견했을 때, 누락 사실과 원인에 대한 추정을 어떻게 다루겠어요?",
        "누락은 확인된 관측으로 기록하고 원인 추정은 별도의 증거로 확인할 가설로 남긴다고 답한다.",
        "관측은 기록이나 결과로 직접 확인한 것이에요. 왜 그랬는지에 대한 가설은 다른 조건을 맞춘 비교나 별도의 증거로 확인해요.",
    ),
    "Edit": (
        "한 회차에 수정 한 가지만 시험하면 무엇을 확인하기 쉬워질까요?",
        "다른 조건을 그대로 두면 결과의 차이를 바꾼 부분과 비교하거나 변경의 효과를 판단하기 쉽다고 답한다.",
        "여러 조건이 함께 바뀌면 결과에 영향을 준 변경을 가리기 어려워요. 바꿀 부분 한 가지를 고르면 전후 차이를 더 분명히 비교할 수 있어요.",
    ),
    "Gate": (
        "이번 수정은 기각됐어요. 기존 방식으로 다른 수정을 한 번 더 시험할지는 무엇을 보고 정하겠어요?",
        "이번 후보를 기각한 것과 전체 실험을 끝내는 것은 별개라고 이해한다. 목표, 시간·비용, 시도 횟수나 남은 가설 등의 종료 기준을 답해도 된다.",
        "Gate는 이번 변경을 받아들일지 결정해요. 반복을 이어갈지는 실험 전에 정한 종료 조건을 적용해 따로 결정해요.",
    ),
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
    if not isinstance(node, str) or node not in THEORY:
        raise ValueError("이해 확인 위치가 잘못되었습니다.")
    return node


def lesson(folder, *, pause=None, explained=None, skip=None, explain=False):
    if sum(arg is not None for arg in (pause, explained, skip)) + explain > 1:
        raise ValueError("한 번에 한 가지 행동만 선택하세요.")
    path = folder / "loop4me-private" / "lesson.json"
    node = pending(folder)
    if pause is not None:
        if pause not in THEORY or (node and node != pause):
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
        if explained is not None or skip is not None or explain:
            raise ValueError("현재 대기 중인 이해 확인이 없습니다.")
        return {"waiting": None}
    question, check, hint = CHECKS[node]
    if any(selected is not None and selected != node for selected in (explained, skip)):
        raise ValueError("대기 중인 개념을 지정하세요.")
    if explained == node or skip == node:
        path.unlink()
        return {"waiting": None, "outcome": "understood" if explained else "skipped"}
    result = {"waiting": node, "question": question, "check": check}
    if explain:
        result["message"] = hint
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--pause", choices=THEORY)
    action.add_argument("--skip", choices=THEORY)
    action.add_argument("--explained", choices=THEORY)
    action.add_argument("--explain", action="store_true")
    args = parser.parse_args()
    try:
        print(json.dumps(lesson(args.folder, pause=args.pause, explained=args.explained,
                                skip=args.skip, explain=args.explain), ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
