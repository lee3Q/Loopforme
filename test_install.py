"""프로젝트 진입점 두 개가 설치 없이 같은 코치를 가리키는지 확인한다."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from install import CLIENTS, ROOT, install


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
                self.assertIn("이미", install(client))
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
                    self.assertIn("설치 완료", install_user(client))
                    target = home / "skills" / "loopforme"
                    self.assertEqual({p.name for p in target.iterdir()},
                                     {"SKILL.md", "FIELD.md", "PROTOCOL.md"} | {p.name for p in (ROOT / "skills/loopforme").glob("*.py")})
                    self.assertIn("name: loopforme", (target / "SKILL.md").read_text())
                    self.assertIn("이미", install_user(client))
                    result = subprocess.check_output([sys.executable, "-B", target / "intake.py"],
                                                     cwd=work, text=True, input="{}")
                    self.assertEqual(json.loads(result), {"step": "onboarding", "message": WELCOME})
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

        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "skills/loopforme"
            shutil.copytree(ROOT / "skills/loopforme", source, ignore=shutil.ignore_patterns("__pycache__"))
            (source / "agreement.py").unlink()
            with patch.dict(os.environ, {"CODEX_HOME": str(root / "config")}):
                with self.assertRaises(ValueError):
                    install_user("codex", root)
                self.assertFalse((root / "config").exists())
