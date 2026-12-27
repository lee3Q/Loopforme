"""Run local nodes and hand model nodes to the active Codex / Claude Code session."""
import argparse
import hashlib
import json
import os
import sys
import tempfile
import uuid
from dataclasses import asdict
from pathlib import Path

import task
from protocol import SessionJob

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"


def dump(value):
    return json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False)


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def version():
    digest = hashlib.sha256()
    for name in ("loop.py", "protocol.py", "task.py"):
        digest.update((ROOT / name).read_bytes())
    return digest.hexdigest()


def save(folder, revision, state):
    # Publish a complete new revision exactly once, including on concurrent resumes.
    with tempfile.NamedTemporaryFile(dir=folder, delete=False, mode="w", encoding="utf-8") as file:
        tmp = Path(file.name)
        try:
            file.write(dump(state))
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            tmp.unlink(missing_ok=True)
            raise
    try:
        os.link(tmp, folder / f"{revision:06}.json")
    except FileExistsError:
        raise ValueError("다른 실행이 먼저 기록했습니다. status로 최신 상태를 확인하세요.")
    finally:
        tmp.unlink(missing_ok=True)


def validate_checks(checks, criteria, partial=False):
    if not isinstance(checks, list):
        raise ValueError("Judge 응답은 항목별 판정 배열이어야 합니다.")
    for item in checks:
        if (not isinstance(item, dict) or type(item.get("pass")) is not bool
                or not isinstance(item.get("evidence"), str) or not item["evidence"].strip()):
            raise ValueError("각 판정에 id, 불리언 pass, 비어 있지 않은 evidence가 필요합니다.")
    ids = [item.get("id") for item in checks]
    if (any(key not in criteria for key in ids) or len(set(ids)) != len(ids)
            or (not partial and set(criteria) != set(ids))):
        raise ValueError(f"각 기준을 정확히 한 번 판정하세요. 필요한 ID {list(criteria)}")


def signature(row):
    return tuple(sorted((c["id"], c["pass"]) for c in row["checks"]))


def gate(history, policy):
    scores = [row["score"] for row in history]
    if all(c["pass"] for c in history[-1]["checks"]):
        return "accepted"
    if policy["stop_on_drop"] and len(scores) >= 2 and scores[-1] < scores[-2]:
        return "score_drop"
    if policy["oscillation"] and len(scores) >= 4:
        a, b, c, d = map(signature, history[-4:])
        if a != b and a == c and b == d:
            return "oscillation"
    window = policy["stall_rounds"]
    if window and len(scores) > window and max(scores[-window:]) <= max(scores[:-window]):
        return "stalled"
    if len(scores) >= policy["max_rounds"]:
        return "round_limit"
    return None


def finish(state, reason):
    state.update(stage="finished", reason=reason, waiting=None)


def consume(state, value):
    stage = state["stage"]
    if stage == "run":
        if value is None:
            raise ValueError("Run에는 실제 산출물이 필요합니다.")
        if hasattr(task, "validate_output"):
            task.validate_output(value)
        state["rounds"].append({"round": len(state["rounds"]) + 1,
                                "candidate": state["candidate"], "change": state["change"],
                                "output": value})
        state["stage"] = "gate_before_judge"
    elif stage == "gate_before_judge":
        validate_checks(value, state["criteria"], partial=True)
        row = state["rounds"][-1]
        row["trace_checks"] = value
        state["stage"] = "judge"
        if len(value) == len(state["criteria"]):
            consume(state, [])
    elif stage == "judge":
        if not isinstance(value, list):
            raise ValueError("Judge 응답은 배열이어야 합니다.")
        value = state["rounds"][-1]["trace_checks"] + value
        validate_checks(value, state["criteria"])
        row = state["rounds"][-1]
        row.update(checks=value, score=sum(c["pass"] for c in value))
        reason = "assessed" if state.get("mode") == "assess" else gate(state["rounds"], state["policy"])
        row["gate"] = reason or "continue"
        if reason:
            finish(state, reason)
        else:
            state["stage"] = "edit"
    elif stage == "edit":
        if (not isinstance(value, dict) or value.get("candidate") is None or
                not isinstance(value.get("change"), str) or not value["change"].strip()):
            raise ValueError("Edit에는 다음 회차의 candidate와 수정 이유 change가 필요합니다.")
        if hasattr(task, "validate_candidate"):
            task.validate_candidate(value["candidate"])
        state.update(stage="run", candidate=value["candidate"], change=value["change"])
    state["waiting"] = None


def node(state):
    source, candidate = state["source"], state["candidate"]
    if state["stage"] == "run":
        return task.run(source, candidate)
    row = state["rounds"][-1]
    if state["stage"] == "gate_before_judge":
        check = getattr(task, "trace_checks", None)
        return check(source, row["output"]) if check else []
    if state["stage"] == "judge":
        return task.grade(source, row["output"])
    return task.edit(source, candidate, row["output"], row["checks"])


def drive(folder, revision, state):
    while state["stage"] != "finished" and not state["waiting"]:
        value = node(state)
        if isinstance(value, SessionJob):
            state["waiting"] = dict(asdict(value), ticket=uuid.uuid4().hex)
        else:
            consume(state, value)
        revision += 1
        save(folder, revision, state)
    show(folder, revision, state)


def show(folder, revision, state):
    graded = [row for row in state["rounds"] if "score" in row]
    best = max(graded, key=lambda row: row["score"], default=None)
    result = {"run_id": folder.name, "stage": state["stage"], "reason": state.get("reason"),
              "trace": str(folder / f"{revision:06}.json"),
              "round_scores": [row["score"] for row in graded],
              "criteria_count": len(state["criteria"]),
              "best_evaluated_round": best["round"] if best else None}
    if best and state.get("mode") == "assess":
        result["checks"] = best["checks"]
        result["all_required_pass"] = all(c["pass"] for c in best["checks"])
    if state["waiting"]:
        result["session_job"] = state["waiting"]
    print(dump(result))


def start(path, output_path=None):
    source = read(path)
    policy = task.POLICY
    if (not task.CRITERIA or type(policy["max_rounds"]) is not int or policy["max_rounds"] < 1
            or type(policy["stall_rounds"]) is not int or policy["stall_rounds"] < 0
            or any(type(policy[k]) is not bool for k in ("oscillation", "stop_on_drop"))):
        raise ValueError("필수 기준과 종료 설정을 확인하세요.")
    state = {"task": task.TITLE, "version": version(), "source": source, "criteria": task.CRITERIA,
             "policy": policy, "candidate": None if output_path else task.initial(source), "change": "초기 버전",
             "stage": "run", "rounds": [], "waiting": None}
    if output_path is not None:
        state.update(mode="assess", change="고정 후보 채점")
        consume(state, read(output_path))
    folder = RUNS / uuid.uuid4().hex[:16]
    folder.mkdir(parents=True)
    save(folder, 0, state)
    print(f"run_id={folder.name}", file=sys.stderr)
    drive(folder, 0, state)


def main():
    cli = argparse.ArgumentParser()
    cmds = cli.add_subparsers(dest="cmd", required=True)
    new = cmds.add_parser("start")
    new.add_argument("input", nargs="?", default=ROOT / "input.json")
    assess = cmds.add_parser("assess", help="이미 만든 결과를 수정 없이 실제 그레이더로 한 번 채점")
    assess.add_argument("input", type=Path)
    assess.add_argument("output", type=Path)
    for cmd in ("status", "resume", "submit", "stop"):
        parser = cmds.add_parser(cmd)
        parser.add_argument("run_id")
        if cmd == "submit":
            parser.add_argument("ticket")
            parser.add_argument("response", type=Path)
    args = cli.parse_args()
    if args.cmd in ("start", "assess"):
        start(args.input, getattr(args, "output", None))
        return
    if len(args.run_id) != 16 or any(ch not in "0123456789abcdef" for ch in args.run_id):
        raise ValueError("start가 출력한 run_id를 사용하세요.")
    folder = RUNS / args.run_id
    revisions = sorted(folder.glob("[0-9]*.json"))
    if not revisions:
        raise ValueError("해당 실행 기록이 없습니다.")
    path = revisions[-1]
    revision, state = int(path.stem), read(path)
    if args.cmd == "status" or (state["stage"] == "finished" and args.cmd != "submit"):
        show(folder, revision, state)
        return
    if args.cmd == "stop":
        finish(state, "user_stop")
        save(folder, revision + 1, state)
        show(folder, revision + 1, state)
        return
    if state["version"] != version():
        raise ValueError("실행 코드가 바뀌었습니다. 기존 기록은 status로 열고 새 버전은 start로 실행하세요.")
    if args.cmd == "submit":
        if not state["waiting"] or state["waiting"]["ticket"] != args.ticket:
            raise ValueError("이 요청은 이미 처리됐거나 현재 요청과 다릅니다.")
        consume(state, read(args.response))
        revision += 1
        save(folder, revision, state)
    drive(folder, revision, state)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError) as exc:
        sys.exit(f"실행을 확인하세요. {exc}")
