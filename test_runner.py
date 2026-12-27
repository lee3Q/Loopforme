"""The same loop can run to completion locally or pause for a session node."""
import json
from pathlib import Path
import shutil
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from install import ROOT

SOURCE = ROOT / "skills/loopforme"


class RunnerTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.package = Path(tmp.name) / "업무"
        shutil.copytree(SOURCE / "assets/loop", self.package)

    def command(self, *args, success=True):
        completed = subprocess.run([sys.executable, "-B", self.package / "loop.py", *args],
                                   capture_output=True, text=True)
        if success:
            self.assertEqual(completed.returncode, 0, completed.stderr)
            return json.loads(completed.stdout)
        self.assertNotEqual(completed.returncode, 0)

    def reply(self, request, value, success=True):
        path = self.package / "reply.json"
        path.write_text(json.dumps(value))
        return self.command("submit", request["run_id"], request["session_job"]["ticket"], path, success=success)

    def test_session_job_can_resume_and_rejects_invalid_or_consumed_responses(self):
        shutil.copyfile(SOURCE / "references/session_task.py", self.package / "task.py")
        job = self.command("start")
        self.assertEqual(self.command("resume", job["run_id"])["session_job"], job["session_job"])
        self.reply(job, {}, success=False)
        judge = self.reply(job, [])
        self.reply(job, [], success=False)
        self.assertEqual(judge["stage"], "judge")
        self.reply(judge, [{"id":"scope","pass":True,"evidence":"duplicate"}], success=False)
        edit = self.reply(judge, [{"id":"faithful","pass":False,"evidence":"조치 전체 누락"}])
        self.assertEqual(edit["stage"], "edit")
        second = self.reply(edit, {"candidate":{"brief":"모든 조치를 포함"},"change":"기한 필터 제거"})
        notes = second["session_job"]["material"]["notes"]
        rows = [{"id":n["id"],"action":n["text"],"due":n["due"] or "미정","owner":n["owner"] or "미정"}
                for n in notes if n["kind"] == "action"]
        judge = self.reply(second, rows)
        result = self.reply(judge, [{"id":"faithful","pass":True,"evidence":"원문과 세 조치가 일치"}])
        self.assertEqual(result["round_scores"], [0, 2])
        self.assertEqual(result["reason"], "accepted")

    def test_stop_at_pending_run(self):
        shutil.copyfile(SOURCE / "references/session_task.py", self.package / "task.py")
        job = self.command("start")
        self.assertEqual(self.command("stop", job["run_id"])["reason"], "user_stop")
        self.assertIsNone(self.command("resume", job["run_id"])["best_evaluated_round"])

    def test_prejudge_gate_reuses_complete_trace_checks(self):
        with (self.package / "task.py").open("a") as stream:
            stream.write('\ntrace_checks = grade\ndef grade(source, output):\n    raise AssertionError("duplicate grading")\n')
        self.assertEqual(self.command("start")["round_scores"], [0, 3])

    def test_non_success_stops(self):
        import importlib.util
        with patch.dict(sys.modules):
            sys.path.insert(0, str(self.package))
            self.addCleanup(sys.path.remove, str(self.package))
            spec = importlib.util.spec_from_file_location("workshop_runner", self.package / "loop.py")
            runner = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(runner)
            a, b, c = [True,False,False], [False,True,False], [True,True,False]
            for patterns, changes, reason in [
                ([a,b,a,b], {}, "oscillation"), ([a,a,a], {"stall_rounds":2}, "stalled"),
                ([c,a], {"stop_on_drop":True}, "score_drop"), ([a], {"max_rounds":1}, "round_limit")]:
                policy = dict(runner.task.POLICY, **changes)
                history = [{"checks":[{"id":str(i),"pass":v} for i,v in enumerate(flags)],
                            "score":sum(flags)} for flags in patterns]
                with self.subTest(reason=reason):
                    self.assertEqual(runner.gate(history, policy), reason)
