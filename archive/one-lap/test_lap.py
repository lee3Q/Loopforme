"""일반 업무와 축소 예시의 실제 전후 및 판정 불변 조건."""
import json
import subprocess
import sys
from copy import deepcopy
from pathlib import Path
from unittest import TestCase
from unittest.mock import patch
from itertools import product

from skills.loopforme import lap
from skills.loopforme.intake import intake

ROOT = Path(__file__).resolve().parent
SKILL = ROOT / "skills" / "loopforme"


def record():
    content = (SKILL / "PRACTICE.md").read_text(encoding="utf-8")
    items = [json.loads(k.split("```")[0]) for k in content.split("```json")[1:]]
    proposal, approval, planned, result = items
    existing = dict(proposal,**approval)
    existing["plan_id"] = lap.plan(proposal)["plan_id"]
    result["id"] = lap.baseline(existing)["id"]
    combined = {**existing, **result}
    planned["id"] = result["id"]
    assert {k:combined[k] for k in lap.DRAFT_FIELDS} == planned
    return with_draft(combined)


def with_draft(record):
    prepared = lap.draft({k:record[k] for k in lap.DRAFT_FIELDS})
    return {**record, "draft_id":prepared["draft_id"]}


def gatepair(goal, keep):
    return {"개선":{"판정":goal}, "유지":{"판정":keep}}


class LapTest(TestCase):
    def setUp(self):
        self.data = record()
        self.before = {k:v for k,v in self.data.items() if k not in ("edit","after","id","draft_id")}

    def cli(self, flag, packet):
        proc = subprocess.run([sys.executable,"-B",SKILL/"lap.py",flag], input=json.dumps(packet,ensure_ascii=False),
                               text=True,capture_output=True)
        return (proc.returncode,json.loads(proc.stdout))

    def test_guide_is_executable(self):
        n, first = self.cli("--before",self.before)
        self.assertEqual(n,0)
        self.assertNotIn("결정",first)
        self.assertEqual(first["id"],self.data["id"])
        self.assertEqual(first["출처"],"기존 기록")
        n, second = self.cli("--compare",self.data)
        self.assertEqual(n,0)
        self.assertEqual(second["결정"],"채택")
        self.assertEqual(second["다음 지시"],self.data["base"]+" "+self.data["edit"])
        self.assertEqual(second["기존 평가"]["개선"]["판정"],lap.FAIL)
        self.assertEqual(second["수정 평가"]["개선"]["판정"],lap.OK)

    def test_all_81_states_no_unearned_acceptance(self):
        states=(lap.OK,lap.FAIL,lap.UNKNOWN)
        counts = {}
        for a,b,c,d in product(states,repeat=4):
            decision,_ = lap.gate(gatepair(a,b),gatepair(c,d))
            counts[decision] = counts.get(decision,0) + 1
            if d == lap.FAIL: self.assertEqual(decision,"기각")
            if decision == "채택": self.assertEqual((a,b,c,d),(lap.FAIL,lap.OK,lap.OK,lap.OK))
        self.assertEqual(counts["채택"],1)
        self.assertEqual(set(counts),{"채택","기각","보류"})

    def test_no_consent_no_scoring(self):
        for denied in (False,"true",1,None):
            with self.subTest(denied=denied), self.assertRaises(ValueError):
                lap.baseline(dict(self.before,confirmed=denied))

    def test_missing_input_and_prior_result_never_means_rerun(self):
        for side in ("before","after"):
            for field in ("input","source","result"):
                bad = deepcopy(self.data)
                bad[side].pop(field)
                with self.subTest(side=side,field=field), self.assertRaises(ValueError):
                    lap.compare(bad)
        for source in ("기존 기록","예상","미실행","아직 안 함"):
            with self.assertRaises(ValueError):
                lap.compare(dict(self.data,after=dict(self.data["after"],source=source)))

    def test_changed_or_missing_inputs_are_deferred(self):
        for changed in (None,"","답만 있고 원문은 미확인","다른 입력"):
            bad = deepcopy(self.data)
            bad["after"]["input"]=changed
            code,out = self.cli("--compare",bad)
            self.assertEqual((code,out["결정"],out["사용할 버전"]),(2,"보류","기존본"))
        invalid = deepcopy(self.data)
        invalid["after"]["feedback"]="금요일을 반드시 넣어라"
        with self.assertRaises(ValueError):lap.compare(invalid)

    def test_locked_request_input_original_evidence_and_criteria(self):
        for k in ("request","input","base","before","prior","plan_id","rules","id"):
            bad = deepcopy(self.data)
            if k=="rules":
                bad[k]["유지"]["how"]["value"]="목요일"
            elif k=="before":
                bad[k]["reviews"]["개선"]["evidence"]="다른 해석"
            elif k=="input":
                bad[k]="유출한 정답을 새 입력에 넣었음"
                bad["before"]["input"]=bad["after"]["input"]=bad[k]
            else:bad[k]="바뀜"
            with self.subTest(changed=k),self.assertRaises(ValueError):lap.compare(bad)

    def test_missing_material_returns_explicit_hold(self):
        for key in ("before","after","id","input","edit","draft_id"):
            bad=deepcopy(self.data)
            bad.pop(key)
            rc,out=self.cli("--compare",bad)
            self.assertEqual((rc,out["결정"]),(2,"보류"))
            self.assertNotIn("수정 결과",out)

    def test_no_solution_or_two_edits_instead_of_one(self):
        for edit in (self.data["base"], [],"미실행","지시 한 줄\n수정 하나 더",""):
            with self.assertRaises(ValueError):lap.compare(dict(self.data,edit=edit))

    def test_human_review_without_quote_not_replaced_by_model(self):
        d=deepcopy(self.data)
        d["rules"]["개선"]["how"]="사람"
        d["before"]["reviews"]["개선"]["by"]="사람"
        d["plan_id"]=lap.plan({k:d[k] for k in lap.PLAN_FIELDS})["plan_id"]
        old={k:v for k,v in d.items() if k in self.before}
        d["id"]=lap.baseline(old)["id"]
        d=with_draft(d)
        self.assertEqual(lap.compare(d)["결정"],"보류")
        for val in ("미확인","",None):
            d["after"]["reviews"]["개선"]={"by":"사람","pass":True,"evidence":val}
            self.assertEqual(lap.compare(d)["결정"],"보류")
        d["after"]["reviews"]["개선"]={"by":"사람","pass":"true","evidence":"검토 완료"}
        self.assertEqual(lap.compare(d)["결정"],"보류")

    def test_regression(self):
        bad=deepcopy(self.data)
        bad["after"]["result"]="화요일 출시는 제안 단계."
        reply=lap.compare(bad)
        self.assertEqual(reply["결정"],"기각")
        self.assertEqual(reply["수정 평가"]["유지"]["판정"],lap.FAIL)
        self.assertEqual(reply["다음 지시"],bad["base"])

    def test_tied_trial_preserves_original(self):
        bad=deepcopy(self.data)
        bad["after"]["result"]=bad["before"]["result"]
        bad["after"]["reviews"]=bad["before"]["reviews"]
        self.assertEqual(lap.compare(bad)["결정"],"기각")

    def test_declining_to_run_example(self):
        with patch.object(lap,"recommend",side_effect=AssertionError):
            self.assertNotIn("결정",lap.sample())
            self.assertIn("제외",intake(history="example")["message"])
            self.assertIn("기본 실습은 여기서",intake(finished=True)["message"])

    def test_sample_runs_real_code_twice_on_identical_source(self):
        for variant,decision in [("scoped","채택"),("broad","기각"),("masked","보류")]:
            seen=[]
            run=lap.recommend
            def observe(d, policy):
                seen.append((deepcopy(d),policy))
                return run(d,policy)
            with patch.object(lap,"recommend",side_effect=observe):
                report=lap.sample(variant,True)
            self.assertEqual(len(seen),2)
            self.assertEqual(seen[0][0],seen[1][0])
            self.assertIsNone(seen[0][1])
            self.assertEqual(seen[1][1],report["수정 한 줄"])
            self.assertEqual(report["결정"],decision)
            self.assertEqual(report["기존 결과"],"B 추천, C 추천")

    def test_program_not_hardcoded_to_recommend_c(self):
        data,_=lap.sample_record()
        data["company"]["previous"]=[]
        self.assertEqual(lap.recommend(data,lap.SCOPED),{"B":"추천","C":"추천"})
        data["company"]["years"]=4
        self.assertEqual(lap.recommend(data,lap.SCOPED),{"B":"제외","C":"제외"})
        data["company"].update(years=1,previous=["B"])
        data["appendix"]["applies_to"]=["C"]
        self.assertEqual(lap.recommend(data,lap.SCOPED),{"B":"추천","C":"제외"})

    def test_unknown_fields_or_wrong_evaluator_cannot_pass(self):
        for how in ("자기 추측",{"op":"magic","value":"금요일"}):
            bad=deepcopy(self.before)
            bad["rules"]["유지"]["how"]=how
            with self.assertRaises(ValueError):lap.baseline(bad)
        for invalid in ({"a":1},None,[]):
            with self.assertRaises(ValueError):lap.baseline(invalid)

    def test_same_output_conflicting_review_not_adopted(self):
        data = deepcopy(self.data)
        data["after"]["result"] = data["before"]["result"]
        reply = lap.compare(data)
        self.assertEqual(reply["결정"],"보류")
        self.assertEqual(reply["사용할 버전"], "기존본")

    def test_known_regression_overrules_missing_check(self):
        for prior in (lap.FAIL,lap.OK,lap.UNKNOWN):
            self.assertEqual(lap.gate(gatepair(prior,lap.UNKNOWN),gatepair(lap.FAIL,lap.OK))[0],"기각")
            self.assertEqual(lap.gate(gatepair(prior,lap.UNKNOWN),gatepair(lap.OK,lap.FAIL))[0],"기각")

    def test_named_quantity_never_matches_numeric_suffix(self):
        from skills.loopforme.check_text import inspect_text
        for text,expected in [("토론 110명", False),("확정 10명", True),("합계 10 명입니다.", True),
                              ("10명단",False),("10.10명",False),("확정 1,110명",False),("1,010명",False),
                              ("원래 100명, 현재 10명.",True),("10명씩",True),("10건",False),("10명분",False),
                              ("-10명",False),("10.0명",False)]:
            with self.subTest(text=text):
                res=inspect_text(text,{"유지":{"op":"quantity","value":"10명"}})
                self.assertIs(res["유지"]["passed"],expected)
        rule={"유지":{"op":"quantity","value":"2,000원"}}
        self.assertTrue(inspect_text("합계 2000 원입니다.",rule)["유지"]["passed"])
        self.assertFalse(inspect_text("합계 12,000원",rule)["유지"]["passed"])
        for invalid in (None,10,"약","대략 20명","1,3원",""):
            with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                lap.validate({"confirmed":True,"version":"test","rules":{"정원":{"op":"quantity","value":invalid}}})

    def test_quantity_in_standalone_export(self):
        from skills.loopforme.build_checks import build
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as td:
            path=Path(td)
            check=build(path,{"version":"demo","confirmed":True,"rules":{"수량":{"op":"quantity","value":"10개"}}})
            out=path/"검사.txt"
            for text,expected in (("110개",False),("총 10개",True)):
                out.write_text(text,encoding="utf-8")
                trial=subprocess.check_output([sys.executable,"-B",str(check),str(out)],text=True)
                self.assertIs(json.loads(trial)["results"]["수량"]["passed"],expected)

    def test_human_confirmation_needs_actual_record(self):
        base = {"by":"사람","pass":True,"evidence":"편집자가 이전에 쓴 종결 표현을 그대로 썼다고 확인"}
        self.assertFalse(lap.has_review(base,"사람"))
        self.assertTrue(lap.has_review({**base, "confirmed":True},"사람"))
        for pending in ("승인 예정","담당자 확인 대기 중","아직 검토 전","회신 대기","매장장님 확인 불가","미확인"):
            self.assertFalse(lap.has_review({**base, "confirmed":True,"evidence":pending},"사람"))
        self.assertFalse(lap.has_review({**base,"confirmed":True,"status":"미확인"},"사람"))

    def test_none_or_pending_can_be_real_observed_output(self):
        for literal in ("없음","미정","모름"):
            data=deepcopy(self.data)
            data["before"]["result"]=literal
            with self.assertRaises(ValueError):lap.checked_run(data,"before")
            data["before"]["observed"]=True
            self.assertEqual(lap.checked_run(data,"before")["result"],literal)
        data["before"]["result"]=""
        with self.assertRaises(ValueError):lap.checked_run(data,"before")

    def test_real_instruction_retains_task_and_condition(self):
        s=lap.sample("scoped",True)
        self.assertEqual(s["다음 지시"],s["기존 지시"]+" "+s["수정 한 줄"])
        for mode in ("masked","broad"):
            other=lap.sample(mode,True)
            self.assertEqual(other["다음 지시"],other["기존 지시"])

    def test_no_material_after_own_task_keeps_own_task(self):
        for spelling in ["내 업무","내 일","내 업무로","내 업무로 시작할게요.","$loopforme 내 업무"]:
            self.assertEqual(intake(task=spelling)["step"],"task")
        for history in (None,"none"):
            self.assertEqual(intake(choice="②",task="자료가 없어요",history=history)["step"],"task")
        self.assertNotIn("공고",intake(task="업무는 주간 보고이고 자료가 없어요.")["message"])
        self.assertIn("공고",intake(task="예시로 바로 해볼게요.")["message"])
        self.assertIn("제안",intake(choice="②",task="재고 조사",input="재고 10개")["message"])

    def test_plan_does_not_score_or_run(self):
        proposal={k:self.before[k] for k in lap.PLAN_FIELDS}
        with patch.object(lap,"judge",side_effect=AssertionError), patch.object(lap,"gate",side_effect=AssertionError):
            plan=lap.plan(proposal)
        self.assertEqual(set(plan),{"제안","plan_id","기준 출처"})
        self.assertEqual(plan["기준 출처"],"기존 기록")
        for word in ("개선","유지","채택","기각","보류","비교할까요?"):
            self.assertIn(word,plan["제안"])
        for word in ("통과했습니다","기각했습니다","채택했습니다","미통과","기존 결과","수정 한 줄"):
            self.assertNotIn(word,plan["제안"])
        for added in ("confirmed","before","id","after","edit"):
            with self.subTest(added=added),self.assertRaises(ValueError):
                lap.plan({**proposal,added:True})

    def test_plan_id_locked_on_cli_before_agreement(self):
        proposal={k:self.before[k] for k in lap.PLAN_FIELDS}
        code,draft=self.cli("--plan",proposal)
        self.assertEqual(code,0)
        self.assertEqual(draft["plan_id"],self.before["plan_id"])
        self.assertEqual(self.cli("--before",dict(self.before,plan_id="다른제안"))[0],2)
        self.assertEqual(self.cli("--before",dict(self.before,confirmed=False))[0],2)
        for k in lap.PLAN_FIELDS:
            data=deepcopy(self.before)
            if k=="rules":data[k]["유지"]["basis"]="이전과 다른 유지 조건"
            elif k=="prior":
                data[k]=data["before"]["result"]="새로 고친 처음 답"
            elif k=="input":
                data[k]=data["before"]["input"]="변경된 원문"
            else:data[k]="변경된 조건"
            with self.subTest(k=k), self.assertRaisesRegex(ValueError,"동의받은"):
                lap.baseline(data)

    def test_new_proposal_requires_new_baseline(self):
        data=deepcopy(self.before)
        data["prior"]=None
        data["plan_id"]=lap.plan({k:data[k] for k in lap.PLAN_FIELDS})["plan_id"]
        with self.assertRaisesRegex(ValueError,"기존 답"):
            lap.baseline(data)
        data["before"]["source"]="이번 실행"
        self.assertEqual(lap.baseline(data)["출처"],"이번 실행")

    def test_known_record_cannot_be_written_after_agreement(self):
        data=deepcopy(self.before)
        data["before"]["result"]="몰래 다른 답으로 평가"
        with self.assertRaisesRegex(ValueError,"처음 답"):
            lap.baseline(data)
        data=deepcopy(self.before)
        data["before"]["source"]="이번 실행"
        with self.assertRaises(ValueError):lap.baseline(data)

    def test_task_packet_excludes_prior_answer_and_feedback(self):
        work=lap.work_input({**self.before,"feedback":"제안만 나온 거예요."})
        change=lap.work_input(self.data,self.data["edit"])
        self.assertEqual(set(work),{"base","input","request"})
        self.assertEqual(change.pop("edit"),self.data["edit"])
        self.assertEqual(change,work)
        self.assertNotIn(self.before["prior"],str(change))
        for bad in ("",self.data["base"],"하나\n두개"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lap.work_input(self.data,bad)

    def test_replace_only_one_span(self):
        changed = {"from": "한 줄로 요약해 줘.", "to":"제안과 결정을 구분해 한 줄로 요약해 줘."}
        raw = deepcopy(self.data)
        fields = lap.work_input(self.data, changed)
        self.assertEqual(fields, dict(request=raw["request"],input=raw["input"],
            base="회의 내용을 제안과 결정을 구분해 한 줄로 요약해 줘."))
        data = with_draft(dict(self.data, edit=changed))
        code, res = self.cli("--compare",data)
        self.assertEqual((code,res["결정"],res["수정 방식"]),(0,"채택","교체"))
        self.assertEqual(res["다음 지시"],fields["base"])
        self.assertEqual(self.data,raw)

    def test_reject_and_defer_replace_preserve_original_instruction(self):
        for status,decision in ((False,"기각"),(None,"보류")):
            trial=deepcopy(self.data)
            trial["edit"] = {"from": self.data["base"],"to":"제안과 결정을 구분해 한 줄로 요약해 줘."}
            trial["after"]["reviews"]["개선"]["pass"] = status
            result = lap.compare(with_draft(trial))
            self.assertEqual(result["결정"],decision)
            self.assertEqual(result["다음 지시"],self.data["base"])

    def test_replace_invalid_not_allowed(self):
        for bad in [{},{"to":"요약."},{"from":"한 줄로","to":"한 줄로"},
                    {"from":"한 줄로","to":"둘로\n설명도"},
                    {"from":"한 줄로","to":"둘로","plus":"두 곳"},
                    {"from":"한 줄로","to":" "},{"from":"없는 문구","to":"요약"},
                    {"from":"한 줄로","to":"원본 덮기\n"}]:
            with self.subTest(bad=bad),self.assertRaises(ValueError):
                lap.compare(dict(self.data,edit=bad))
        for context in [dict(self.data,request=self.data["base"]),
                        dict(self.data,base=self.data["base"]+" "+self.data["base"])]:
            with self.subTest(context=context),self.assertRaises(ValueError):
                lap.work_input(context,{"from":"한 줄로","to":"한 문장으로"})

    def test_notice_replaces_rule_without_carrying_feedback(self):
        before={"request":"메모를 기존 신청자용과 신규 모집용 공지 두 개로 나눠 짧게 써 줘.",
                "base":"각 공지에는 끝에 신청 주소를 붙여 줘.",
                "input":"기존 신청자는 5층으로 변경. 새 참가자 모집. 신청.example",
                "prior":"처음 만든 공지", "feedback":"예전에 한 지적"}
        rule="신청 주소는 추가로 신청할 일이 있는 사람에게만 안내해 줘."
        after=lap.work_input(before, {"from":before["base"], "to":rule})
        self.assertEqual(after,dict(request=before["request"],base=rule,input=before["input"]))
        self.assertNotIn(before["base"],str(after))

    def test_draft_output_is_only_work(self):
        subject = {k:self.data[k] for k in lap.DRAFT_FIELDS}
        code,res = self.cli('--draft',subject)
        self.assertEqual(code,0)
        self.assertEqual(res['draft_id'],self.data['draft_id'])
        self.assertEqual(res['업무'],dict(request=self.data['request'],input=self.data['input'],
                                      base=self.data['base']+' '+self.data['edit']))
        for k in ['before','after','prior','checks','rules','reviews','feedback','정답']:
            with self.subTest(k=k),self.assertRaises(ValueError):lap.draft({**subject,k:'몰래 제공'})
        self.assertNotIn(self.data['prior'], str(res))

    def test_draft_cannot_score_or_apply(self):
        with patch.object(lap,"judge",side_effect=AssertionError), patch.object(lap,"gate",side_effect=AssertionError):
            subject={k:self.data[k] for k in lap.DRAFT_FIELDS}
            dry=lap.draft(subject)
            self.assertNotIn("결정",dry)
            self.assertNotIn("after",dry)
            for x in ['없는 값',None,'',8]:
                with self.assertRaises(ValueError):lap.draft(dict(subject,id=x))

    def test_switched_candidate_requires_fresh_run(self):
        for field,new in [('edit','다른 조건을 더한 뒤 작성해 줘.'),('draft_id',None),('draft_id','다른 값')]:
            status,answer=self.cli('--compare',{**self.data,field:new})
            self.assertEqual((status,answer['결정'],answer['사용할 버전']),(2,'보류','기존본'))

    def test_draft_uses_single_substitution(self):
        candidate={k:self.data[k] for k in lap.DRAFT_FIELDS}
        candidate["edit"]={"from":"한 줄로","to":"한 문장으로"}
        dry=lap.draft(candidate)
        self.assertEqual(dry["업무"]["base"],"회의 내용을 한 문장으로 요약해 줘.")
        self.assertEqual(dry["업무"]["input"],candidate["input"])
        self.assertEqual(dry["업무"]["request"],candidate["request"])


class ReviewGroundingTest(TestCase):
    """판정 도구가 확인할 수 있는 직접 인용과 단순 수량의 경계."""

    def cafe(self):
        text = "오늘 유리잔 2상자, 유리잔 2개 추가, 내일 뚜껑 4묶음, 오늘 냅킨 3팩 취소, 오늘 빨대 8봉"
        request = "카페 발주서에서 오늘 필요한 것만 적어줘"
        proposal = dict(request=request, base=request, input=text, prior="유리잔 4개, 빨대 8봉",
                        rules={"개선": dict(what="단위를 구분한다.", basis="상자와 개를 구분한다.", how="코치"),
                               "유지": dict(what="오늘 필요한 품목만 남긴다.",
                                          basis="빨대 8봉을 유지하고 내일 뚜껑과 취소한 냅킨을 제외한다.", how="코치")})
        keep = {"by":"코치", "pass":True, "evidence":"유리잔과 빨대 8봉만 있고 내일 뚜껑과 취소한 냅킨은 없다."}
        before = dict(input=text, result=proposal["prior"], source="기존 기록", reviews={
            "개선": {"by":"코치", "pass":False, "evidence":"상자를 개수에 더했다."}, "유지": keep})
        baseline = {**proposal, "before":before, "confirmed":True, "plan_id":lap.plan(proposal)["plan_id"]}
        after = dict(input=text, source="이번 실행", result="유리잔 2상자, 유리잔 2개 추가, 빨대 8봉", reviews={
            "개선": {"by":"코치", "pass":True, "evidence":"유리잔을 단위별로 적었다."}, "유지": dict(keep)})
        return with_draft(dict(baseline, id=lap.baseline(baseline)["id"],
                               edit="단위가 다르면 수량을 따로 적어줘.", after=after))

    def test_stale_passing_evidence_cannot_authorize_adoption(self):
        data = self.cafe()
        self.assertEqual(lap.compare(data)["결정"], "채택")
        data["after"]["result"] = "유리잔 2상자, 유리잔 2개 추가, 빨대 9봉"
        report = lap.compare(data)
        self.assertEqual((report["결정"], report["다음 지시"]), ("보류", data["base"]))
        row = report["수정 평가"]["유지"]
        self.assertEqual(row["판정"], lap.UNKNOWN)
        for part in ("빨대", "8봉", "9봉"):
            self.assertIn(part, row["근거"])
        data["after"]["reviews"]["유지"] = {"by":"코치", "pass":False, "evidence":"빨대 8봉이 9봉으로 바뀌었다."}
        self.assertEqual(lap.compare(data)["결정"], "기각")

    def test_source_and_answer_quotes_are_separate_and_optional(self):
        data = self.cafe()
        review = data["after"]["reviews"]["유지"]
        review.update(input_quote="오늘 빨대 8봉", result_quote="빨대 8봉")
        self.assertEqual(lap.compare(data)["결정"], "채택")
        for key, wrong, label in (("input_quote", "오늘 빨대 9봉", "원문"),
                                  ("result_quote", "오늘 빨대 8봉", "결과"),
                                  ("result_quote", "", "결과"), ("result_quote", ["빨대"], "결과")):
            trial = deepcopy(data)
            trial["after"]["reviews"]["유지"][key] = wrong
            report = lap.compare(trial)
            self.assertEqual(report["결정"], "보류")
            self.assertIn(label, report["수정 평가"]["유지"]["근거"])
        review.pop("input_quote")
        self.assertEqual(lap.compare(data)["결정"], "채택")

    def test_quantity_and_quote_check_in_baseline_as_well(self):
        data = self.cafe()
        prior = {k:data[k] for k in (*lap.PLAN_FIELDS, "plan_id", "confirmed", "before")}
        prior["prior"] = prior["before"]["result"] = "유리잔 4개, 빨대 18봉"
        prior["plan_id"] = lap.plan({k:prior[k] for k in lap.PLAN_FIELDS})["plan_id"]
        self.assertEqual(lap.baseline(prior)["기존 평가"]["유지"]["판정"], lap.UNKNOWN)
        review = prior["before"]["reviews"]["유지"]
        review.update(result_quote="8봉", evidence="결과에 해당 수량이 있다.")
        self.assertEqual(lap.baseline(prior)["기존 평가"]["유지"]["판정"], lap.UNKNOWN)

    def review(self, source, result, note, criterion="품목 수량을 확인한다."):
        rules = {key:dict(what=criterion, basis="자료와 답을 대조한다.", how="코치") for key in lap.ROLES}
        reviews = {key:{"by":"코치", "pass":True, "evidence":note} for key in lap.ROLES}
        checked = lap.judge(rules, dict(input=source, result=result, reviews=reviews))
        self.assertEqual(checked["개선"]["판정"], checked["유지"]["판정"])
        return checked["유지"]["판정"]

    def test_name_and_quantity_must_match_even_with_other_items(self):
        for source, result, note in [
                ("빨대 8봉", "냅킨 8봉, 빨대 18봉", "빨대 8봉을 유지했다."),
                ("| 모래 | 7명 |", "| 모래 | 8명 |", "모래 7명이 원문과 일치한다."),
                ("수첩 1,000권", "수첩 1,001권", "수첩 1000 권을 유지했다."),
                ("서류 2건", "서류 0건", "서류 2건이 있다."),
                ("8봉", "9봉", "8봉을 유지했다."),
                ("빨대(8봉)", "빨대(9봉)", "빨대 8봉을 유지했다."),
                ("종이 8장", "종이 9장", "종이는 8장이다.")]:
            with self.subTest(result=result):
                self.assertEqual(self.review(source, result, note), lap.UNKNOWN)

    def test_no_inference_from_nonliteral_counts_or_negative_examples(self):
        for source, result, note in [
                ("빨대 8봉", "빨대 08 봉", "빨대 8봉과 일치한다."),
                ("수첩 1,000권", "수첩 1000 권", "수첩 1,000권을 유지했다."),
                ("빨대 8봉 취소", "빨대 2봉", "취소한 빨대 8봉을 빼고 적었다."),
                ("빨대 8봉", "빨대 9봉", "빨대 8봉이 아닌 9봉을 표시했다."),
                ("빨대 8봉", "빨대 9봉", "빨대 8봉을 제외했다."),
                ("빨대 8봉", "빨대 9봉", "빨대 8봉 이상을 만족한다."),
                ("빨대 8봉", "빨대 7봉", "최대 빨대 8봉 조건을 지킨다."),
                ("빨대 8봉, 빨대 1봉", "빨대 9봉", "두 행 중 빨대 8봉을 포함했다."),
                ("빨대 8봉", "빨대 9봉", "빨대 8봉에 추가분을 더한 합계다."),
                ("빨대 8봉, 추가 1봉", "빨대 9봉", "빨대 8봉, 추가 1봉을 더한 값이 맞다."),
                ("빨대 8봉", "빨대 8봉, 빨대 2봉", "빨대 8봉을 유지했다."),
                ("오후 2시", "14:00", "오후 2시 그대로다."),
                ("물 2리터", "물 2000mL", "물 2리터와 같다."),
                ("빨대 8봉", "빨대 2상자", "빨대 8봉에 해당한다."),
                ("빨대 8봉", "다른품목 9봉", "빨대 8봉은 빠졌다.")]:
            with self.subTest(note=note):
                self.assertEqual(self.review(source, result, note), lap.OK)
        for criterion in ("합산 수량을 표시한다.", "신청은 최소 8명이다.", "정원은 최대 10명이다."):
            self.assertEqual(self.review("참가자 8명", "참가자 9명", "참가자 8명 기준을 충족한다.", criterion), lap.OK)

    def test_optional_one_page_respects_the_approval_boundary(self):
        skill = (SKILL / "SKILL.md").read_text(encoding="utf-8")
        page = skill.split("### 요청할 때만 한 장으로 보기", 1)[1].split("### 동의한 다음", 1)[0]
        for text in ("기본 답변에는 붙이지 않는다", "입력", "Judge", "누가 어떻게 판정",
                     "바꿀 자리", "Edit", "동의 후 기존 답을 평가한 뒤", "Gate",
                     "기각하거나 보류", "끝낼 때", "실행 동의가 아니다", "다시 실행하지 않는다",
                     "따로 요청한 경우에만", "대화에만 남긴다"):
            self.assertIn(text, page)
