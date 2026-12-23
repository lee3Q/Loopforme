"""프로젝트 안에 Loop4me를 설치한다. 기존 설치는 덮어쓰지 않는다."""
import argparse
from pathlib import Path
import shutil

ROOT = Path(__file__).resolve().parent
CLIENTS = {"codex": ".agents", "claude": ".claude"}


def install(client, root=ROOT):
    source = root / "skills" / "loop4me"
    target = root / CLIENTS[client] / "skills" / "loop4me"
    for parent in (target.parent.parent, target.parent, target):
        if parent.is_symlink():
            raise ValueError("링크가 아닌 새 프로젝트에서 실행하세요.")
    files = [source / "SKILL.md", *sorted(source.glob("*.py"))]
    if not all(item.is_file() and not item.is_symlink() for item in files):
        raise ValueError("배포 폴더에 원본 스킬 파일이 있는지 확인하세요.")
    if target.exists():
        if all((target / item.name).is_file() and not (target / item.name).is_symlink()
               and (target / item.name).read_bytes() == item.read_bytes() for item in files):
            return "같은 버전이 이미 설치되어 있습니다."
        raise ValueError(f"기존 폴더를 보존했습니다. 새 폴더에 압축을 풀어 주세요. {target}")
    target.mkdir(parents=True)
    try:
        for item in files:
            with item.open("rb") as src, (target / item.name).open("xb") as dest:
                shutil.copyfileobj(src, dest)
    except OSError as error:
        raise ValueError(f"설치를 마치지 못했습니다. 새 폴더에서 다시 실행하세요. {error}") from error
    return f"설치 완료. 이 폴더에서 도구를 새로 여세요. {target}"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("client", choices=CLIENTS)
    try:
        print(install(parser.parse_args().client))
    except (ValueError, OSError) as error:
        parser.error(str(error))
