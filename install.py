"""프로젝트 진입점을 확인하거나 --user로 현재 사용자에게 Loopforme를 설치한다."""
import argparse
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
CLIENTS = {"codex": ".agents", "claude": ".claude"}
MODULES = ("field", "agreement", "build_checks", "check_text", "criteria", "design", "edit", "gate",
           "handoff", "intake", "lecture_demo", "lesson", "loop", "progress", "record")


def install(client, root=ROOT):
    entry = root / CLIENTS[client] / "skills" / "loopforme" / "SKILL.md"
    source = root / "skills" / "loopforme" / "SKILL.md"
    if not entry.is_file() or not source.is_file() or not source.with_name("intake.py").is_file():
        raise ValueError("실습 파일이 빠져 있습니다. 저장소를 새 폴더에 복제해 주세요.")
    pointer = "../../../skills/loopforme/SKILL.md"
    if (pointer not in entry.read_text(encoding="utf-8")
            or (entry.parent / pointer).resolve() != source.resolve()):
        raise ValueError(f"기존 파일을 보존했습니다. 공통 코치 경로를 확인하세요. {entry}")
    return "이미 저장소에 포함되어 있습니다. 이 폴더에서 " + (
        "Codex를 열고 $loopforme" if client == "codex" else "Claude Code를 열고 /loopforme"
    ) + "를 입력하세요."


def install_user(client, root=ROOT):
    config, default = {"codex": ("CODEX_HOME", ".codex"),
                       "claude": ("CLAUDE_CONFIG_DIR", ".claude")}[client]
    home = Path(os.environ.get(config) or Path.home() / default).expanduser()
    if not home.is_absolute():
        raise ValueError(f"{config}에는 절대 경로를 지정하세요.")
    source = root / "skills" / "loopforme"
    files = [source / "SKILL.md", source / "FIELD.md", source / "PROTOCOL.md", *(source / f"{name}.py" for name in MODULES)]
    if (source.is_symlink() or not all(f.is_file() and not f.is_symlink() for f in files)
            or not files[0].read_text(encoding="utf-8").startswith("---\nname: loopforme\n")):
        raise ValueError("skills/loopforme의 원본 파일을 확인하세요.")
    target = home / "skills" / "loopforme"
    if target.is_symlink():
        raise ValueError(f"기존 링크를 보존했습니다. {target}")
    if target.exists():
        if not all((target / f.name).is_file() and not (target / f.name).is_symlink()
                   and (target / f.name).read_bytes() == f.read_bytes() for f in files):
            raise ValueError(f"기존 설치와 내용이 달라 덮어쓰지 않았습니다. {target}")
        status = "같은 버전이 이미 설치되어 있습니다."
    else:
        target.parent.mkdir(parents=True, exist_ok=True)
        with TemporaryDirectory(dir=target.parent) as temp:
            staged = Path(temp) / "loopforme"
            staged.mkdir(mode=0o700)
            for f in files:
                shutil.copyfile(f, staged / f.name)
            staged.rename(target)
        status = "사용자 설치 완료."
    command = "$loopforme" if client == "codex" else "/loopforme"
    return f"{status} {target}\n새 세션에서 loopforme를 입력하세요. 명시적 호출은 {command}입니다."


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=CLIENTS)
    parser.add_argument("--user", action="store_true", help="모든 프로젝트에서 쓸 수 있도록 사용자 폴더에 설치")
    args = parser.parse_args()
    try:
        print(install_user(args.client) if args.user else install(args.client))
    except (ValueError, OSError) as error:
        parser.error(str(error))
