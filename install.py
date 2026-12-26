"""이전 설치 명령 호환용. Git에 포함된 진입점과 공통 코치를 확인만 한다."""
import argparse
from pathlib import Path

ROOT = Path(__file__).resolve().parent
CLIENTS = {"codex": ".agents", "claude": ".claude"}


def install(client, root=ROOT):
    entry = root / CLIENTS[client] / "skills" / "loop4me" / "SKILL.md"
    source = root / "skills" / "loop4me" / "SKILL.md"
    if not entry.is_file() or not source.is_file() or not source.with_name("intake.py").is_file():
        raise ValueError("실습 파일이 빠져 있습니다. 저장소를 새 폴더에 복제해 주세요.")
    pointer = "../../../skills/loop4me/SKILL.md"
    if (pointer not in entry.read_text(encoding="utf-8")
            or (entry.parent / pointer).resolve() != source.resolve()):
        raise ValueError(f"기존 파일을 보존했습니다. 공통 코치 경로를 확인하세요. {entry}")
    return "이미 저장소에 포함되어 있습니다. 이 폴더에서 " + (
        "Codex를 열고 $loop4me" if client == "codex" else "Claude Code를 열고 /loop4me"
    ) + "를 입력하세요."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=CLIENTS)
    args = parser.parse_args()
    try:
        print(install(args.client))
    except (ValueError, OSError) as error:
        parser.error(str(error))
