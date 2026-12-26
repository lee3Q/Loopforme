"""Build or check the participant ZIP against an explicit set of repository files."""
import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZIP_DEFLATED, ZipFile, ZipInfo

from install import CLIENTS, MODULES

ROOT = Path(__file__).resolve().parent
ARCHIVE = ROOT / "dist" / "Loop4Me.zip"


def source_files():
    """Archive path -> repository path. Never collect files from the working tree by glob."""
    paths = {"README.md": "docs/quickstart.md", "install.py": "install.py"}
    for name in ("공유-한장.html", "공유-한장.md", "종이-기록지.pdf"):
        paths[name] = f"docs/{name}"
    for directory in CLIENTS.values():
        for alias in ("loop4me", "loopforme"):
            key = f"{directory}/skills/{alias}/SKILL.md"
            paths[key] = key
    for name in ("SKILL.md", "FIELD.md", "PROTOCOL.md", *(f"{m}.py" for m in MODULES)):
        key = f"skills/loopforme/{name}"
        paths[key] = key
    result = {}
    for entry, source in sorted(paths.items()):
        path = ROOT / source
        if not path.is_file() or path.resolve() != path:
            raise ValueError(f"파일이 빠졌거나 링크입니다. {source}")
        result[f"Loop4Me/{entry}"] = path
    return result


def check(archive=ARCHIVE):
    expected = source_files()
    with ZipFile(archive) as z:
        if sorted(z.namelist()) != sorted(expected):
            raise ValueError("ZIP에 빠진 파일, 중복 파일 또는 허용하지 않은 파일이 있습니다.")
        for name, source in expected.items():
            if z.read(name) != source.read_bytes():
                raise ValueError(f"원본과 내용이 다릅니다. {name}")
    return len(expected)


def build(archive=ARCHIVE):
    archive.parent.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=archive.parent) as tmp:
        candidate = Path(tmp) / archive.name
        with ZipFile(candidate, "w") as z:
            for name, path in source_files().items():
                info = ZipInfo(name)
                info.create_system = 3
                info.external_attr = 0o100644 << 16
                z.writestr(info, path.read_bytes(), compress_type=ZIP_DEFLATED, compresslevel=9)
        count = check(candidate)
        candidate.replace(archive)
        return count


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--check", action="store_true", help="저장소 파일과 ZIP을 대조합니다")
    group.add_argument("--build", action="store_true", help="검사 후 dist/Loop4Me.zip을 교체합니다")
    args = parser.parse_args()
    try:
        total = build() if args.build else check()
    except (ValueError, OSError, BadZipFile) as error:
        parser.exit(1, f"{error}\n")
    print(f"Loop4Me.zip과 저장소 원본 {total}개 일치")
