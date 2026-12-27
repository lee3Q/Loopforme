import json
import os
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from zipfile import ZipFile

from install import COMMANDS, FILES
from package_workshop import ARCHIVE, build, check


class WorkshopDistributionTests(TestCase):
    def test_shipped_zip_matches_sources(self):
        self.assertEqual(check(), 5 + len(FILES))
        with ZipFile(ARCHIVE) as z:
            local = z.read("Loopforme/시작.html").decode()
            for public_link in ("github.com", "github.io", "githubusercontent.com"):
                self.assertNotIn(public_link, local)
            readme = z.read("Loopforme/README.md").decode()
            for phrase in (*COMMANDS.values(), "skills/loopforme/SKILL.md", "RUN.md"):
                self.assertIn(phrase, local)
                self.assertIn(phrase, readme)
            for name in FILES:
                self.assertIn("Loopforme/skills/loopforme/" + name, z.namelist())
            self.assertFalse(any("/runs/" in name or "/archive/" in name for name in z.namelist()))

    def test_rebuild_and_detect_stale_or_private_files(self):
        with TemporaryDirectory() as folder:
            target = Path(folder) / "rebuild.zip"
            self.assertEqual(build(target), 5 + len(FILES))
            with ZipFile(target) as rebuilt, ZipFile(ARCHIVE) as published:
                for item in published.namelist():
                    self.assertEqual(rebuilt.read(item), published.read(item))
            with ZipFile(target, "a") as z:
                z.writestr("Loopforme/TRACE.json", "{}")
            with self.assertRaisesRegex(ValueError, "허용하지 않은"):
                check(target)
            with ZipFile(target, "w") as z, ZipFile(ARCHIVE) as src:
                for name in src.namelist():
                    z.writestr(name, b"old" if name.endswith("/task.py") else src.read(name))
            with self.assertRaisesRegex(ValueError, "task.py"):
                check(target)

    def test_install_from_extracted_archive_and_run_outside_both_trees(self):
        with TemporaryDirectory() as tmp:
            base = Path(tmp)
            project = base / "압축 해제/Loopforme"
            work = base / "다른 업무"
            work.mkdir()
            with ZipFile(ARCHIVE) as archive:
                archive.extractall(project.parent)
            env = dict(os.environ, HOME=str(base), CODEX_HOME=str(base / ".codex"),
                       CLAUDE_CONFIG_DIR=str(base / ".claude"), PYTHONUTF8="1")
            env.pop("PYTHONPATH", None)

            def run(script, *args, data=""):
                return subprocess.check_output([sys.executable, "-B", script, *args], env=env,
                                               input=data, cwd=work, encoding="utf-8")

            for client, command in COMMANDS.items():
                installer = project / "install.py"
                self.assertIn(command, run(installer, client))
                self.assertIn("설치 완료", run(installer, client, "--user"))
                self.assertIn("이미", run(installer, client, "--user"))
                target = base / ("." + client) / "skills/loopforme"
                for name in FILES:
                    self.assertEqual((project / "skills/loopforme" / name).read_bytes(),
                                     (target / name).read_bytes())
                result = json.loads(run(target / "assets/loop/loop.py", "start"))
                self.assertEqual(result["reason"], "accepted")
                self.assertEqual(result["round_scores"], [0, 3])
                self.assertEqual(list(work.iterdir()), [])
