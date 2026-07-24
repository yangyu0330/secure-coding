# 요구사항 추적표

원천 확인: `secure-coding-slide.v2.pdf` p.25, p.26, p.29, p.31, p.35, p.36과 `how-to-use-git.pdf` p.12~14. 강의 PDF는 비공개이며 공개 Git에 넣지 않는다.

| 강의 최소 기능 | 구현 | 검증 상태 |
| --- | --- | --- |
| 가입 | `marketplace.auth`: 가입·로그인·프로필·비밀번호 변경·관리자 생성 | 계정/기반 gate CONFIRMED 0.99; 집중 42 passed |
| 상품 등록·조회 | `marketplace.products`: CRUD·내 상품·이미지 | 제품/채팅 gate CONFIRMED 0.94; 공격 경계 4 passed |
| 사용자 간 소통 | `marketplace.chat`: 전체/1:1 Socket.IO와 same-origin 공식 client asset | spoof/격리/rate/정지 공격 경계 4 passed, 재개 브라우저 global/direct PASS |
| 악성 사용자·상품 차단 | `marketplace.moderation`: 신고·hide·suspend·audit | 독립 gate CONFIRMED 0.96 |
| 사용자 간 송금 | `marketplace.wallet`: 데모 포인트·원장·idempotency | 독립 gate CONFIRMED 0.96 |
| 상품 검색 | `marketplace.products`: 제목·설명 검색 | LIKE/XSS 문자열 안전성 확인 |
| 관리자 관리 | `marketplace.moderation`: 사용자·상품·신고 관리 | 독립 gate CONFIRMED 0.96 |

| 보안 체크 | 구현 |
| --- | --- |
| 비밀번호/secret/CSRF | Argon2id, 운영 secret 환경변수, Flask-WTF CSRF |
| SQL Injection/XSS | ORM/바인딩, 자동 이스케이프와 `textContent` |
| IDOR/입력 검증 | 서버 소유권·역할 검사, 필드별 길이/형식/범위 |
| 파일 업로드 | 실제 이미지 검사, 재인코딩, private storage |
| 채팅/오류 | 인증·schema·rate limit, 일반화 오류·로그 redaction |
| 전송 암호화 | 운영 reverse proxy에서 HTTPS/WSS만 노출, 운영 Secure 쿠키·HSTS |
| DB 최소 권한 | SQLite/업로드는 서비스 계정 전용 OS 권한, 외부 DB는 전용 CRUD 계정 |

검증 대상 코드 SHA `38776631064db191923942b752357c7256756bf2`에서 최종 자동 검증은 146 passed/88.40%이며, Ruff, BasedPyright 오류 gate, Bandit, pip-audit, lockfile 검사도 PASS다. Playwright-managed Chromium fallback의 필수 브라우저 흐름과 12개 캡처의 visual A/B도 PASS다.
