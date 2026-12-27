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
            for phrase in ("① 지난 대화로 시작하기", "② 내 업무로 시작하기", "③ 예시로 바로 해보기",
                           "지난 대화로 시작할게요.", "이 폴더의 skills/loopforme/SKILL.md", *COMMANDS.values()):
                self.assertIn(phrase, local)
                self.assertIn(phrase, readme)
            for name in ("sample.json", "PRACTICE.md", "lap.py"):
                self.assertIn("Loopforme/skills/loopforme/" + name, z.namelist())
            self.assertNotIn("Loopforme/종이-기록지.pdf", z.namelist())

    def test_zip_has_separate_optional_prompts_and_comparison_consent(self):
        with ZipFile(ARCHIVE) as archive:
            page = archive.read("Loopforme/시작.html").decode("utf-8")
            guide = archive.read("Loopforme/README.md").decode("utf-8")
        prompts = (("plan-copy", "내 체크리스트와 루프를 한 장으로 보여줘."),
                   ("agree", "네, 그 기준으로 한 번 비교해 주세요."),
                   ("reuse-copy", "다음 업무에 붙여 쓸 문구도 주세요."))
        positions = []
        for key, text in prompts:
            self.assertIn(text, guide)
            self.assertEqual(page.count(f'<span id="{key}">{text}</span>'), 1)
            self.assertEqual(page.count(f'data-copy="{key}"'), 1)
            positions.append(page.index(text))
        self.assertEqual(positions, sorted(positions))
        self.assertIn("동의할 때만", page)
        self.assertIn("재사용 전 확인 필요", page)

    def test_conflicting_commands_have_a_visible_fallback(self):
        with ZipFile(ARCHIVE) as archive:
            page=archive.read('Loopforme/시작.html').decode('utf-8')
            self.assertLess(page.index('id="claude"'),page.index('id="direct"'))
            self.assertLess(page.index('id="direct"'),page.index('id="first"'))
            self.assertIn("같은 이름이 여럿이면",page)
            self.assertIn('이 폴더의 skills/loopforme/SKILL.md를 읽고 Loopforme 실습을 시작해 주세요.',page)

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
                    z.writestr(name, b"old" if name.endswith("/field.py") else src.read(name))
            with self.assertRaisesRegex(ValueError, "field.py"):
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
                first = json.loads(run(target / "intake.py", data="{}"))
                self.assertIn("① 지난 대화로 시작하기", first["message"])
                for prompt, step in (("지난 대화로 시작할게요.", "excerpt"),
                                     ("② 내 업무로 시작하기", "task"),
                                     ("③ 예시로 바로 해보기", "prepare")):
                    response = json.loads(run(target / "intake.py", data=json.dumps({"task": prompt})))
                    self.assertEqual(response["step"], step)
                proposal = json.loads(run(target / "lap.py", "--sample"))
                self.assertEqual(response["message"], proposal["안내"])
                self.assertNotIn("결정", proposal)
                self.assertNotIn("수정 결과", proposal)
                for variant, decision in (("scoped", "채택"), ("broad", "기각"), ("masked", "보류")):
                    tested = json.loads(run(target / "lap.py", "--sample", "--agree", "--variant", variant))
                    self.assertEqual(tested["결정"], decision)
                    self.assertEqual(tested["사용할 버전"], "수정본" if decision == "채택" else "기존본")
                    self.assertEqual(tested["기존 결과"], "B 추천, C 추천")
                    self.assertIn("B 제외", tested["수정 결과"])
                self.assertEqual(list(work.iterdir()), [])
