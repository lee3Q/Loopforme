"""프로젝트 진입점을 확인하거나 --user로 현재 사용자에게 Loopforme를 설치한다."""
import argparse
import json
import os
import shutil
from pathlib import Path
from tempfile import TemporaryDirectory, mkdtemp

ROOT = Path(__file__).resolve().parent
CLIENTS = {"codex": ".agents", "claude": ".claude"}
FILES = (
    "SKILL.md",
    "assets/loop/ADR.md",
    "assets/loop/RUN.md",
    "assets/loop/input.json",
    "assets/loop/loop.py",
    "assets/loop/protocol.py",
    "assets/loop/sample-trace.json",
    "assets/loop/task.py",
    "references/build.md",
    "references/checklist.md",
    "references/improve.md",
    "references/session-trace.json",
    "references/session_task.py",
    "references/workshop.md",
)
COMMANDS = {"codex": "$loopforme", "claude": "/loopforme"}


def checked_files(root):
    source = root / "skills" / "loopforme"
    expected = root.resolve() / "skills" / "loopforme"
    files = [source / name for name in FILES]
    for name, path in zip(FILES, files):
        if not path.is_file() or path.is_symlink() or path.resolve() != expected / name:
            raise ValueError(f"원본 파일이 없거나 링크입니다. 공개 저장소 main에서 누락된 파일을 다시 받아 주세요. {path}")
        if not path.stat().st_size:
            raise ValueError(f"파일이 비어 있습니다. {path}")
    try:
        json.loads((source / "assets/loop/input.json").read_text(encoding="utf-8"))
    except ValueError as error:
        raise ValueError("회의 예제 assets/loop/input.json을 확인하세요.") from error
    if not files[0].read_text(encoding="utf-8").startswith("---\nname: loopforme\n"):
        raise ValueError("skills/loopforme/SKILL.md의 이름을 확인하세요.")
    return files


def install(client, root=ROOT):
    checked_files(root)
    entry = root / CLIENTS[client] / "skills" / "loopforme" / "SKILL.md"
    source = root / "skills" / "loopforme" / "SKILL.md"
    if not entry.is_file() or entry.is_symlink():
        raise ValueError(f"프로젝트 진입 파일을 확인하세요. {entry}")
    pointer = "../../../skills/loopforme/SKILL.md"
    content = entry.read_text(encoding="utf-8")
    if (not content.startswith("---\nname: loopforme\n") or pointer not in content
            or (entry.parent / pointer).resolve() != source.resolve()):
        raise ValueError(f"기존 파일을 보존했습니다. 공통 코치 경로를 확인하세요. {entry}")
    return (f"프로젝트에 이미 포함되어 있습니다. {root}\n"
            f"이 폴더를 열고 새 대화에서 {COMMANDS[client]}를 입력하세요.\n"
            "실습할 업무 또는 개선할 스킬을 알려 주세요.")


def install_user(client, root=ROOT):
    config, default = {"codex": ("CODEX_HOME", ".codex"),
                       "claude": ("CLAUDE_CONFIG_DIR", ".claude")}[client]
    home = Path(os.environ.get(config) or Path.home() / default).expanduser()
    if not home.is_absolute():
        raise ValueError(f"{config}에는 절대 경로를 지정하세요.")
    files = checked_files(root)
    target = home / "skills" / "loopforme"
    target.parent.mkdir(parents=True, exist_ok=True)
    lock = home / ".loopforme-install-lock"
    try:
        lock.mkdir()
    except FileExistsError:
        raise ValueError(f"다른 설치가 진행 중인지 확인하세요. 중단된 설치라면 빈 잠금 폴더를 제거하고 재시도하세요. {lock}")
    try:
        current = target.is_dir() and not target.is_symlink() and all(
            (target / name).is_file() and (target / name).resolve() == target.resolve() / name
            and (target / name).read_bytes() == f.read_bytes() for name, f in zip(FILES, files))
        previous = [target.with_name("loop4me")]
        if client == "codex" and home.resolve() == (Path.home() / ".codex").resolve():
            agents = Path.home() / ".agents" / "skills"
            if agents.resolve() != target.parent.resolve():
                previous.extend(agents / name for name in ("loopforme", "loop4me"))
        if not current:
            previous.append(target)
        moved = []
        with TemporaryDirectory(dir=home) as temp:
            staged = Path(temp) / "loopforme"
            if not current:
                staged.mkdir(mode=0o700)
                for name, f in zip(FILES, files):
                    destination = staged / name
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    shutil.copyfile(f, destination)
            try:
                for old in previous:
                    if old.exists() or old.is_symlink():
                        backups = old.parent.parent / "loopforme-backups"
                        backups.mkdir(mode=0o700, exist_ok=True)
                        saved = Path(mkdtemp(dir=backups)) / old.name
                        old.rename(saved)
                        moved.append((old, saved))
                if not current:
                    staged.rename(target)
            except OSError:
                for old, saved in reversed(moved):
                    saved.rename(old)
                raise
        status = "같은 버전이 이미 설치되어 있습니다." if current else "사용자 설치 완료."
        backups = "".join(f"\n백업: {saved} (기존 위치: {old})" for old, saved in moved)
        return (f"{status} {target}{backups}\n새 대화에서 {COMMANDS[client]}를 입력하세요.\n"
                "실습할 업무 또는 개선할 스킬을 알려 주세요. 이전 화면이 나오면 도구를 다시 여세요.")
    finally:
        lock.rmdir()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=CLIENTS)
    parser.add_argument("--user", action="store_true", help="모든 프로젝트에서 쓸 수 있도록 사용자 폴더에 설치")
    args = parser.parse_args()
    try:
        print(install_user(args.client) if args.user else install(args.client))
    except (ValueError, OSError) as error:
        parser.error(str(error))
