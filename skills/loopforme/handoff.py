"""최종 인계 또는 지금까지 설계한 ADR과 재사용 루프를 만든다."""

import argparse
from difflib import SequenceMatcher
import json
import os
import re
import sys
from pathlib import Path
from tempfile import NamedTemporaryFile

if __package__:
    from .criteria import known
    from .design import write_new
    from .gate import gate, read
else:
    from criteria import known
    from design import write_new
    from gate import gate, read


def summary(value, runs):
    if (not known(value) or len(value) > 100 or not value.isprintable()
            or re.search(r"@|://|[/\\]|loop4me-private|\d{3}[- ]?\d{3,4}[- ]?\d{4}", value)):
        raise ValueError("식별 정보와 경로 없이 한 줄 100자 이내로 요약하세요.")
    for run in runs:
        for key in ("input", "result", "user_edit"):
            raw = run.get(key)
            if not known(raw):
                continue
            # 짧은 원문 전체와 긴 원문 일부의 직접 복사를 차단한다. 최종 검토는 사람의 몫이다.
            source = " ".join(raw.split()).casefold()
            target = " ".join(value.split()).casefold()
            match = SequenceMatcher(None, source, target, autojunk=False).find_longest_match()
            if source in target or match.size >= 8:
                raise ValueError("원문을 옮기지 말고 관측을 요약하세요.")
    return value.strip()


def handoff(folder, data):
    private = folder / "loop4me-private"
    if private.stat().st_mode & 0o077:
        raise ValueError("비공개 폴더 권한을 확인하세요.")
    state = read(private / "edit.json")
    unchanged = state["mode"] == "기존 유지"
    if unchanged:
        if not state.get("adopted"):
            raise ValueError("유지할 기존 절차가 필요합니다.")
        comparison = "해당 없음 (변경 없이 종료)"
    else:
        state = gate(folder, {})
        if state["next"] != "정리":
            raise ValueError("게이트 판정 또는 생략 결정을 먼저 저장하세요.")
        comparison = " · ".join(
            label + " " + (state[key]["report"]["decision"] if key in state else "미실행")
            for label, key in (("B", "comparison"), ("C", "final"))
        )

    decision = state["decision"]
    fields = {"업무", "근거 요약", "다음 확인 시점"}
    if not unchanged:
        fields.update(("변경점", "채택 조건"))
    if decision == "기각":
        fields.add("재검증 조건")
    if (not isinstance(data, dict) or data.keys() - {"retain", "재사용 후보", "feedback"} != fields | {"confirmed"}
            or type(data["confirmed"]) is not bool):
        raise ValueError("확인 여부와 다음 요약만 필요합니다. " + ", ".join(sorted(fields)))
    retain = data.get("retain", [])
    if (not isinstance(retain, list)
            or any(k not in ("share", "private", "feedback") for k in retain)
            or len(set(retain)) != len(retain)):
        raise ValueError("보관할 항목을 목록으로 지정하세요.")
    if ("feedback" in retain) != ("feedback" in data) or (
            "feedback" in data and not known(data["feedback"])):
        raise ValueError("보관에 동의한 피드백 문구만 별도로 지정하세요.")
    runs = [state["reported_practice"]]
    for key in ("comparison", "final"):
        if key in state:
            runs.extend(state[key]["reported_runs"].values())
    public = {key: summary(data[key], runs) for key in fields}
    if unchanged:
        public.update({"변경점": "없음", "채택 조건": "해당 없음 (기존 유지)"})
    public.update({"비교 결과": comparison, "최종 결정": decision})
    order = ["업무", "근거 요약", "변경점", "채택 조건", "비교 결과", "최종 결정",
             "재검증 조건", "다음 확인 시점"]
    candidate = data.get("재사용 후보", "없음")
    if candidate != "없음":
        candidate = summary(candidate, runs)
    public["다음 업무에 재사용할 후보"] = candidate
    page = "Loopforme 실습 요약\n\n이번 과제에서 해결한 것과 남은 판단\n" + "".join(
        f"{key}  {public[key]}\n" for key in order if key in public)
    page += f"\n다음 업무에 재사용할 후보 (미검증)  {candidate}\n"
    page += "새 업무에서 별도로 검증합니다. 이번 사례로 공통 스킬을 변경하지 않습니다.\n"
    if not data["confirmed"] or not retain:
        return {"preview": page}

    replay = {
        "요약": public,
        "다음 실행": [
            "참가자가 새로 지정한 자료와 버전을 확인한다.",
            "채택본을 적용한다." if state["adopted"] is not None else
            "채택은 보류 중이다. 기존 절차를 기준선으로 삼고 빠진 근거부터 확인한다.",
            "실제 결과와 사용자 수정을 기록하고 다음 확인 시점에 근거를 대조한다.",
        ],
        "기존 절차": state["original"],
        "채택본": state["adopted"],
        "판정 근거": state,
    }
    if decision == "기각":
        replay["다음 실행"].append("재검증 조건을 충족할 때만 동일 B 비교와 새 C 시험을 진행한다.")
    share = folder / "loop4me-share.txt"
    target = private / "replay.json"
    feedback = private / "feedback.json"
    paths = {}
    if "share" in retain and (share.exists() or share.is_symlink()):
        raise ValueError("기존 공유본을 보존합니다.")
    # 일부 저장 후 중단된 경우 같은 내용만 재사용한다.
    for key, path, content in (("private", target, replay),
                               ("feedback", feedback, {"feedback": data.get("feedback")})):
        if key not in retain:
            continue
        try:
            write_new(path, content)
        except FileExistsError:
            if read(path) != content:
                raise ValueError("기존 비공개 파일과 다른 내용입니다.") from None
        paths[key] = str(path)
    if "share" in retain:
        with NamedTemporaryFile(mode="w", encoding="utf-8", dir=folder) as temp:
            temp.write(page)
            temp.flush()
            os.link(temp.name, share)
        paths["share"] = str(share)
    return paths


TAKEAWAY_LAYOUT = {
    "adr": ("ADR.md", "설계 결정 기록 (ADR)",
            ("배경과 목표", "결정과 이유", "검토한 대안", "관측과 판정", "남은 질문")),
    "loop": ("LOOP.md", "재사용 루프",
             ("다음에 준비할 입력", "Run · 실행", "Trace · 기록", "Judge · 평가",
              "Edit · 수정", "Gate · 채택 결정", "종료 조건", "다음에 이어갈 행동")),
}


def takeaway(folder, data, *, only=None):
    """미리보기는 파일을 읽거나 쓰지 않는다. 승인한 내용만 새 파일로 저장한다."""
    if not isinstance(data, dict) or data.keys() != {"confirmed", "status", "adr", "loop"}:
        raise ValueError("확인 여부, 현재 상태, ADR, 재사용 루프를 지정하세요.")
    if type(data["confirmed"]) is not bool or data["status"] not in ("중단", "완료"):
        raise ValueError("파일 저장 동의와 실제 실습 종료 상태를 확인하세요.")
    documents = {}
    for key, (filename, title, headings) in TAKEAWAY_LAYOUT.items():
        sections = data[key]
        if (not isinstance(sections, dict) or sections.keys() != set(headings)
                or any(not isinstance(body, str) or not body.strip() for body in sections.values())):
            raise ValueError(f"{filename}의 모든 항목에 실제 내용이나 미정·미실행 상태를 넣으세요.")
        documents[filename] = f"# {title}\n\n실습 상태 · {data['status']}\n" + "".join(
            f"\n## {heading}\n\n{sections[heading].strip()}\n" for heading in headings
        )
    if only is not None:
        if only not in documents:
            raise ValueError("승인 대상은 ADR.md 또는 LOOP.md입니다.")
        documents = {only: documents[only]}
    if not data["confirmed"]:
        return {"preview": documents}
    if folder is None:
        raise ValueError("참가자가 승인한 로컬 저장 경로를 지정하세요.")
    if folder.is_symlink():
        raise ValueError("결과를 저장할 실제 폴더를 지정하세요.")
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    missing = {}
    for filename, content in documents.items():
        path = folder / filename
        if path.is_symlink():
            raise ValueError(f"기존 {filename}을 보존했습니다. 다른 폴더를 선택하세요.")
        if not path.exists():
            missing[path] = content
        elif not path.is_file() or path.read_bytes() != content.encode("utf-8"):
            raise ValueError(f"기존 {filename}을 보존했습니다. 다른 폴더를 선택하세요.")
    for path, content in missing.items():
        # 승인 미리보기와 동일한 이름을 쓰고 기존 임시 파일도 덮어쓰지 않는다.
        staging = folder / f".{path.name}.tmp"
        fd = os.open(staging, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as temp:
                temp.write(content)
            os.link(staging, path)
        finally:
            staging.unlink()
    return {"saved": {filename: str(folder / filename) for filename in documents}}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path, nargs="?")
    parser.add_argument("--takeaway", action="store_true")
    parser.add_argument("--only", choices=("ADR.md", "LOOP.md"))
    args = parser.parse_args()
    if args.only and not args.takeaway:
        parser.error("--only는 --takeaway와 함께 사용하세요.")
    if args.folder is None and not args.takeaway:
        parser.error("실습 폴더를 지정하세요.")
    try:
        data = json.load(sys.stdin)
        result = takeaway(args.folder, data, only=args.only) if args.takeaway else handoff(args.folder, data)
        print(json.dumps(result, ensure_ascii=False))
    except (ValueError, OSError) as error:
        parser.error(str(error))
