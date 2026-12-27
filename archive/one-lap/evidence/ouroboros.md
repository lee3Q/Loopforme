# Ouroboros 실행 기록 · 2026-12-24 KST

## Seed 점검

원본 Loopforme-seed-v2.yaml의 SHA-256은 `b17acdfc475813e0dd698cafcc47c88a2dc6e49c0e1cc10a693e2edd822356ae`다. 설치 버전 0.65.7에서 YAML을 읽고 `ouroboros.core.seed.Seed.model_validate`로 원본과 실행본을 검증했다. 원본은 그대로 유효했다. 두 객체의 acceptance_criteria가 순서와 내용까지 같고 15개임을 확인했다.

실행본의 SHA-256은 `5a220621ae4a064cca7c79b75326cb00941821f00afd5bebae951a4b35cc2b8f`다. 재현용 seed_id와 실행 범위 네 항목만 추가했다.

1. 격리 작업 트리에서 구현하고 원격 반영은 통합 담당에게 맡긴다.
2. 공통 스킬·강의 자료·수동 제출 양식을 만들고, 기록이 없으면 탐색만 건너뛴다. 기준과 설계는 실행 전에 합의한다.
3. 표준 라이브러리로 로컬 재개, 검사 생성과 실행, 독립 평가 자료와 비교 및 저장을 지원한다.
4. 요청된 여섯 업무 상황을 합성 자료로 검증하고 실행·모의·검토를 구분한다.

기준과 채택 조건의 큰 틀은 Run 전에 정하고 Judge에서는 관측 후 채점법을 구체화해 Edit 전에 고정한다. 비교가 필요한 경우에만 A·B·C를 사용한다. 필수 실패가 입증된 경우 기각하고 그 외 판단 근거가 부족하면 보류한다.

## 실행 경로와 복구

- Git 기준점은 `7883d36`이다. MCP `ouroboros_start_execute_seed`에 저장소 바깥 상위 폴더의 seed_path를 주면 `Seed path escapes allowed directories`가 반환됐다. 경로 제한을 유지하고 같은 내용을 seed_content로 전달했다. Codex 백엔드, quality_first, auto_evaluate와 auto_evolve 활성화로 실제 실행했다.
- 실행기에서 10개 의존 묶음, 15개 완료를 기록했다. 실행 성공만으로 검증 완료를 인정하지 않았다. 아래는 실행 로그에서 식별자와 경로를 뺀 발췌다.

```text
20:08:35Z ac_index=3 verifier_rejection_recorded  unsupported evidence claims: tests_passed
20:08:35Z ac_index=3 ac.completed success=True
20:26:33Z ac_index=8 verifier_rejection_recorded  unsupported evidence claims: commands_run
20:26:33Z ac_index=8 ac.completed success=True
20:26:35Z parallel_completed success_count=15 failure_count=0
```

- 0.65.7에서 완료 상태는 `Execution complete; formal evaluation enqueued`인데 MCP와 CLI의 job_result는 `Execution complete`만 반환했다. 후속 ID가 보이지 않으면 `ouroboros job events <job_id>`의 완료 이벤트에서 `data.result_meta.chained_evaluate_job_id`를 읽어 복구할 수 있다. 실제 중복 실행 없이 연결 평가를 찾았다. 관측 화면의 완료 수치도 개별 실행 로그보다 늦게 갱신됐다. 원인까지 확인하지 못했으며 도구 설정을 변경하지 않았다.
- 최초 평가는 `NO CHECKS EXECUTED`로 0/15 미승인이었다. 기본 저장소에는 테스트 명령 설정이 없었다. 의미 검토에서도 1·8·10·13번의 절차상 결함을 지적했다. 자동 Ralph가 별도 트리에서 시작됐다.
- 최초 구현에서 Python 캐시를 제외하고 코드와 테스트를 통합 브랜치에 반영했다. 확정 전 실행 차단, 판정표 고정, 재평가, 기존 유지 인계 및 공유 요약 검사를 수정하고 `.ouroboros/mechanical.toml`에 실행 가능한 검사 명령을 명시했다.
- 통합 커밋 `5b7bef9`에 대해 같은 Seed와 15개 조건을 넣고 `ouroboros_start_evaluate`의 working_dir을 통합 브랜치로 지정했다. 중복 자동 수정은 끄고 1단계 검사 실행과 2단계 검토로 최종 승인됐다. [검증 결과](evaluation.json)와 [명령별 출력](tests.txt)을 참조한다.
- 후속 Ralph에서 확인한 업무 미정 처리와 Trace 완료 전 확정 검사를 통합했다. 새 대화에 따로 C를 제공한 [이메일 실습](mail-session.json)도 수행했다. 추가 수정본 `8b8d52a`에 같은 조건으로 다시 실행한 결과 69개 테스트와 15개 인수 조건이 모두 통과했다. 평가 JSON에는 마지막 승인 결과의 필드만 남겼다.
- 자동 검사 재대조까지 반영한 `7f0634d`에서 다시 정식 평가했다. 테스트 71개와 15개 조건 모두 승인됐다. 별도 세션의 독립 검수도 통과했다. 자동 수정 중 생성된 Python 캐시와 통합본의 기존 승인 흐름을 대체하는 실험 코드는 PR에 포함하지 않았다.

## 자동 수정 시간 초과

초기 평가가 미승인되면서 생성된 별도 트리에서 자동 Ralph가 2세대 구현을 수행했다. 같은 15개 조건을 다시 진행하는 도중 첫 반복의 1,800초 제한에 도달했다. 제한 시간 안에 끝나지 않은 원인을 특정 모델이나 프로그램 결함으로 단정할 증거는 없다. 완료 이벤트와 실행 로그에서 발췌했다.

```text
2026-12-23T20:58:22Z  codex_cli_runtime.task_cancelled
evolution.generation.cancelled
status=failed  stop_reason=iteration_timeout  failure_reason_code=timeout
Iterations: 1/3
Ralph iteration 1 exceeded 1800s timeout.
```

0.65.7에서 자동 평가와 자동 진화를 켠 뒤 첫 판정이 거절되고, 후속 세대 한 번의 실행 시간이 위 한도를 넘는 경우다. 한도 변경이나 같은 작업의 재전송은 하지 않았다. 미완성 분기는 로컬에 별도 보존했다. 업무 미정 처리, 설계 확정 전 완료 방지, 자동 검사 재대조는 통합본에 선별 반영했다. 자동 반복 자체는 수렴하지 않았다. 같은 Seed의 통합 브랜치에서 수동으로 수정·독립 검증·Ouroboros 정식 재평가까지 마친 결과가 이 PR의 승인 근거다.
