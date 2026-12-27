"""프로젝트 진입점 두 개가 설치 없이 같은 코치를 가리키는지 확인한다."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from install import CLIENTS, COMMANDS, FILES, ROOT, install


class InstallTest(unittest.TestCase):
    def test_both_clients_use_the_common_skill(self):
        source = ROOT / "skills" / "loopforme" / "SKILL.md"
        for client, directory in CLIENTS.items():
            with self.subTest(client=client):
                entry = ROOT / directory / "skills" / "loopforme" / "SKILL.md"
                content = entry.read_text(encoding="utf-8")
                self.assertIn("name: loopforme", content.split("---")[1])
                self.assertIn("](../../../skills/loopforme/SKILL.md)", content)
                self.assertEqual((entry.parent / "../../../skills/loopforme/SKILL.md").resolve(), source)
                message = install(client)
                self.assertIn("이미", message)
                self.assertIn(COMMANDS[client], message)
                self.assertIn("① 지난 대화로 시작하기", message)
                self.assertEqual(entry.read_text(encoding="utf-8"), content)

    def test_legacy_command_never_copies_or_replaces_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "skills" / "loopforme"
            source.mkdir(parents=True)
            for name in ("SKILL.md", "intake.py", "private.json"):
                (source / name).write_text(name)
            for client, directory in CLIENTS.items():
                target = root / directory / "skills" / "loopforme"
                with self.assertRaises(ValueError):
                    install(client, root)
                self.assertFalse(target.exists())
                target.mkdir(parents=True)
                (target / "SKILL.md").write_text("custom")
                with self.assertRaises(ValueError):
                    install(client, root)
                self.assertEqual((target / "SKILL.md").read_text(), "custom")
                self.assertEqual({p.name for p in target.iterdir()}, {"SKILL.md"})

    def test_user_install_is_portable_and_preserves_changes(self):
        import os
        import subprocess
        import sys
        import json
        from unittest.mock import patch
        from install import install_user
        from skills.loopforme.intake import WELCOME

        for client, env in (("codex", "CODEX_HOME"), ("claude", "CLAUDE_CONFIG_DIR")):
            with self.subTest(client=client), TemporaryDirectory() as tmp:
                home = Path(tmp) / "설치 경로"
                work = Path(tmp) / "다른 업무"
                work.mkdir()
                with patch.dict(os.environ, {env: str(home)}):
                    message = install_user(client)
                    self.assertIn("설치 완료", message)
                    self.assertIn(COMMANDS[client], message)
                    self.assertIn("① 지난 대화로 시작하기", message)
                    target = home / "skills" / "loopforme"
                    self.assertEqual({p.name for p in target.iterdir()},
                                     {"SKILL.md", "FIELD.md", "PROTOCOL.md", "PRACTICE.md", "sample.json"} | {p.name for p in (ROOT / "skills/loopforme").glob("*.py")})
                    self.assertIn("name: loopforme", (target / "SKILL.md").read_text())
                    (target / "local.txt").write_text("기존 개인 파일")
                    self.assertIn("이미", install_user(client))
                    self.assertFalse((home / "loopforme-backups").exists())
                    self.assertEqual((target / "local.txt").read_text(), "기존 개인 파일")
                    result = subprocess.check_output([sys.executable, "-B", target / "intake.py"],
                                                     cwd=work, text=True, input="{}")
                    self.assertEqual(json.loads(result), {"step": "onboarding", "message": WELCOME})
                    for part in ("① 지난 대화로 시작하기", "② 내 업무로 시작하기", "③ 예시로 바로 해보기"):
                        self.assertIn(part, WELCOME)
                    self.assertEqual(list(work.iterdir()), [])
                    (target / "SKILL.md").write_text("custom")
                    (target / "memo.txt").write_text("개인 메모")
                    alias = target.with_name("loop4me")
                    alias.mkdir()
                    (alias / "custom.txt").write_text("별칭 수정")
                    self.assertIn("백업", install_user(client))
                    backups = home / "loopforme-backups"
                    self.assertEqual(next(backups.glob("*/loopforme/SKILL.md")).read_text(), "custom")
                    self.assertEqual(next(backups.glob("*/loopforme/memo.txt")).read_text(), "개인 메모")
                    self.assertEqual(next(backups.glob("*/loop4me/custom.txt")).read_text(), "별칭 수정")
                    self.assertFalse(alias.exists())
                    self.assertIn("이미", install_user(client))

    def test_projects_have_one_command(self):
        for directory in CLIENTS.values():
            self.assertEqual({p.name for p in (ROOT / directory / "skills").iterdir()}, {"loopforme"})

    def test_incomplete_source_does_not_create_a_broken_install(self):
        import os
        import shutil
        from unittest.mock import patch
        from install import install_user

        for missing in ("agreement.py", "sample.json", "PRACTICE.md", "lap.py"):
            with self.subTest(missing=missing), TemporaryDirectory() as tmp:
                root = Path(tmp)
                for d in ("skills", ".agents"):
                    shutil.copytree(ROOT / d, root / d, ignore=shutil.ignore_patterns("__pycache__"))
                (root / "skills/loopforme" / missing).unlink()
                with patch.dict(os.environ, {"CODEX_HOME": str(root / "config")}):
                    with self.assertRaisesRegex(ValueError, missing):
                        install_user("codex", root)
                    with self.assertRaisesRegex(ValueError, missing):
                        install("codex", root)
                    self.assertFalse((root / "config").exists())

    def test_codex_default_home_moves_collisions_only_and_preserves_permissions(self):
        import os
        from unittest.mock import patch
        from install import install_user

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            for base in (".codex", ".agents"):
                for folder in ("loopforme", "loop4me", "other"):
                    path = root / base / "skills" / folder / "memo.txt"
                    path.parent.mkdir(parents=True)
                    path.write_text(base + folder)
                    path.chmod(0o600)
            with patch.object(Path, "home", return_value=root), patch.dict(os.environ, {"CODEX_HOME": ""}):
                message = install_user("codex")
                self.assertEqual(message.count("백업:"), 4)
                self.assertIn("이미", install_user("codex"))
            target = root / ".codex/skills/loopforme"
            self.assertEqual({p.name for p in target.iterdir()}, set(FILES))
            for base in (".codex", ".agents"):
                self.assertEqual((root / base / "skills/other/memo.txt").read_text(), base + "other")
                for folder in ("loopforme", "loop4me"):
                    saved, = (root / base / "loopforme-backups").glob("*/" + folder + "/memo.txt")
                    self.assertEqual(saved.read_text(), base + folder)
                    if os.name == "posix":
                        self.assertEqual(saved.stat().st_mode & 0o777, 0o600)
                    self.assertIn(str(saved.parent), message)

    def test_restore_after_interrupted_update(self):
        import os
        from unittest.mock import patch
        from install import install_user

        with TemporaryDirectory() as tmp:
            home = Path(tmp)
            target = home / "skills/loopforme"
            target.mkdir(parents=True)
            (target / "memo.txt").write_text("이전 상태")
            rename = Path.rename

            def fail_staging(path, dest):
                if dest == target and "loopforme-backups" not in path.parts:
                    raise OSError("설치 중단")
                return rename(path, dest)

            with patch.dict(os.environ, {"CODEX_HOME": tmp}), patch.object(Path, "rename", fail_staging):
                with self.assertRaisesRegex(OSError, "설치 중단"):
                    install_user("codex")
            self.assertEqual((target / "memo.txt").read_text(), "이전 상태")
            self.assertFalse((home / ".loopforme-install-lock").exists())
