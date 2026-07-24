# 테스트 계획

정상·실패·공격 시나리오를 분리하고, 결과가 없는 계획을 PASS로 쓰지 않는다.

| 구분 | 시나리오 | 기대 관찰값 |
| --- | --- | --- |
| 정상 | 가입→로그인→프로필/비밀번호 변경→POST 로그아웃 | 성공 redirect, Argon2id hash, 보호 route 차단 |
| 실패 | 중복 사용자명, 로그인 5회 실패, CSRF 누락, 재인증 누락 | 4xx/잠금, 상태 변경 없음 |
| 정상 | 상품 등록·목록·상세·검색·수정·삭제, 정상 이미지 | 목록/상세 반영, private 저장 이미지 |
| 공격 | 타인 상품 UUID, SQL/XSS 문자열, 위장/초과 이미지 | 403/4xx, DB/파일 불변, script 실행 없음 |
| 정상 | 전체/1:1 채팅 | 허용 room만 수신 |
| 공격 | 익명 연결, sender spoof, 잘못된 schema, 6번째 전송, 정지 세션 | reject/disconnect, 저장/전달 없음 |
| 정상 | 데모 포인트 송금 | 송신·수신 변화 합계 0, 원장 1건 |
| 공격 | 음수/자기/잔액 초과/동일 key/동시 송금 | 4xx 또는 안전 replay, 음수 잔액 없음 |
| 정상 | 신고 제출과 관리자 hide/suspend | 상태 변경과 audit row |
| 공격 | 중복/11번째 신고, 일반 사용자 관리자 요청 | rate limit/403, 대상 상태 불변 |
| 공통 | 오류/헤더/쿠키/로그 | traceback·secret·SQL detail 없음 |

최종 자동 실행: `uv run pytest --cov=marketplace --cov-report=term-missing --cov-fail-under=85`, `uv run ruff check .`, `uv run bandit -r marketplace -ll`, `PYTHONUTF8=1 PYTHONIOENCODING=utf-8 uv run pip-audit`, `uv lock --check`.

브라우저 QA는 사용자 A/B와 관리자에서 가입→상품/이미지→검색→채팅→송금→신고→hide/suspend를 확인한다. in-app Browser plugin이 없어서 Playwright-managed Chromium fallback을 사용했다. 초기 client URL은 400/`window.io` undefined였고 local official asset으로 최소 수정했다. 재개 실행은 global/direct chat, 1,200-point 송금, reports, admin hide/suspend, session revocation, XSS search와 safe 404를 모두 PASS로 확인했다.
