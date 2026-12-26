from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from install import CLIENTS, install


class InstallTest(unittest.TestCase):
    def test_project_local_install_preserves_existing(self):
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "skills" / "loop4me"
            source.mkdir(parents=True)
            for name in ("SKILL.md", "coach.py", "private.json"):
                (source / name).write_text(name)
            for client, directory in CLIENTS.items():
                install(client, root)
                self.assertIn("이미", install(client, root))
                target = root / directory / "skills" / "loop4me"
                self.assertEqual({p.name for p in target.iterdir()}, {"SKILL.md", "coach.py"})
                (target / "SKILL.md").write_text("custom")
                with self.assertRaises(ValueError):
                    install(client, root)
                self.assertEqual((target / "SKILL.md").read_text(), "custom")
