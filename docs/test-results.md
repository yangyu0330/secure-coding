# 테스트 결과

## 기능별/독립 gate

| 범위 | 실제 결과 |
| --- | --- |
| 계정·기반 | gate CONFIRMED 0.99; 집중 pytest 42 passed |
| 제품·채팅 | gate CONFIRMED 0.94; 집중 pytest 46 passed; 제품 공격 4 passed, 채팅 공격 4 passed |
| 앱 통합 | gate CONFIRMED 0.96; 통합 pytest 5 passed |
| 송금·신고·관리자 | 독립 gate CONFIRMED 0.96; 워커 46/46, migration round-trip, Ruff PASS, basedpyright 0 errors |

송금 수동 결과는 98,800/101,200의 합계 보존과 idempotency replay였다. 신고는 10건 허용 후 11번째 429, 관리자는 상품 hide·사용자 suspend와 audit action을 확인했다.

## 최종 자동 검증

검증 대상 코드 SHA: `38776631064db191923942b752357c7256756bf2`

| 명령/도구 | 실제 결과 |
| --- | --- |
| pytest + coverage | **146 passed**, line coverage **88.40%** (기준 85%) |
| Ruff | PASS |
| BasedPyright | 오류 **0건** (`--level error`) |
| Bandit | High/Medium/Low **0건**, 2,381 LOC |
| pip-audit | PASS, 알려진 취약 의존성 **0건** |
| `uv lock --check` | PASS, 70 packages |

`pip-audit`는 PyPI에 배포하지 않은 로컬 프로젝트 자체는 건너뛰고 lockfile로 해석된 제3자 패키지를 검사했다.

### 수집/로캘의 투명한 수정 기록

처음 전체 수집은 `tests/test_products_upload.py`의 package 접두어 없는 fixture plugin 때문에 133개 수집 뒤 1 collection error가 났다. `pytest_plugins`를 `tests.test_products_crud`로 최소 수정하고 `--collect-only` 10개 확인 뒤 당시 143 passed를 실행했다. 최종 고정 환경에서 전체 회귀 검증을 다시 수행한 결과는 146 passed다.

초기 `uv run pip-audit`는 Windows 한국어 경로와 활성 code page의 UTF-8 decode 차이로 막혔다. 코드·의존성 변경 없이 `PYTHONUTF8=1 PYTHONIOENCODING=utf-8`로 재현/실행해 최종 PASS를 얻었다. 두 항목은 숨기지 않지만 최종 실행 실패가 아니다.

## 브라우저 QA

**PASS (Playwright-managed Chromium fallback).** in-app Browser plugin이 없어서 Playwright-managed Chromium을 사용했다. 초기 시도에서는 구 `/socket.io/socket.io.js`가 400을 반환해 `window.io`가 없었고, 당시 `/chat` general 500도 관찰됐다. current source에서 template 복구/검증을 한 뒤 공식 `socket.io-client@4.8.1` local asset으로 최소 수정했다.

재개 실행은 사용자 A/B의 `/chat` 200, same-origin asset 200, global/direct message 전달, 재인증 후 1,200-point 송금과 98,800/101,200 잔액·history, product/user reports, admin reports/products/users, hide/suspend와 suspended-session redirect를 PASS로 확인했다. `<script>alert(1)</script>` 검색은 실행/원문 렌더 없이 안전했고 존재하지 않는 경로는 generic 404였다. 12개 캡처의 visual A/B도 PASS였다. 브라우저에서 동일 idempotency 키를 다시 보내는 시도는 재실행하지 않았고, 그 동작은 자동화된 idempotency/동시성 테스트로 검증했다. 이 결과는 in-app Browser의 통과 주장이 아니라 Playwright-managed Chromium fallback 결과다.
