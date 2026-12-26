"""프로젝트 진입점 두 개가 설치 없이 같은 코치를 가리키는지 확인한다."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from install import CLIENTS, ROOT, install


class InstallTest(unittest.TestCase):
    def test_both_clients_use_the_common_skill(self):
        source = ROOT / "skills" / "loop4me" / "SKILL.md"
        for client, directory in CLIENTS.items():
            with self.subTest(client=client):
                entry = ROOT / directory / "skills" / "loop4me" / "SKILL.md"
                content = entry.read_text(encoding="utf-8")
                self.assertIn("name: loop4me", content.split("---")[1])
                self.assertIn("](../../../skills/loop4me/SKILL.md)", content)
                self.assertEqual((entry.parent / "../../../skills/loop4me/SKILL.md").resolve(), source)
                self.assertIn("이미", install(client))
                self.assertEqual(entry.read_text(encoding="utf-8"), content)

    def test_legacy_command_never_copies_or_replaces_files(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "skills" / "loop4me"
            source.mkdir(parents=True)
            for name in ("SKILL.md", "intake.py", "private.json"):
                (source / name).write_text(name)
            for client, directory in CLIENTS.items():
                target = root / directory / "skills" / "loop4me"
                with self.assertRaises(ValueError):
                    install(client, root)
                self.assertFalse(target.exists())
                target.mkdir(parents=True)
                (target / "SKILL.md").write_text("custom")
                with self.assertRaises(ValueError):
                    install(client, root)
                self.assertEqual((target / "SKILL.md").read_text(), "custom")
                self.assertEqual({p.name for p in target.iterdir()}, {"SKILL.md"})
