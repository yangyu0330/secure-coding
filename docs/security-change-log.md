# 보안 변경 기록

| 취약한 출발점/위험 | 최소 변경 | 검증 |
| --- | --- | --- |
| 평문/약한 비밀번호 | Argon2id hash만 저장, 평문 로그 금지 | 계정 gate CONFIRMED 0.99 |
| 하드코딩 secret | 운영 `SECRET_KEY` 환경변수 필수, `.env` Git 제외 | 누락 secret/override 거부 확인 |
| CSRF 부재 | 상태 변경 POST에 Flask-WTF 적용 | 누락 토큰 POST 거부 |
| SQL Injection | SQLAlchemy ORM/바인딩, 검색어 통제 | 특수문자 검색 안전성 확인 |
| XSS | Jinja autoescape, 채팅 `textContent` | unsafe sink 검사 |
| IDOR | 상품 write 시 seller/admin 서버 비교 | guessed UUID 403 |
| 입력/업로드 검증 부재 | server validator, Pillow verify/re-encode, private UUID storage | 정상 이미지·위장/초과/경로 공격 테스트 |
| 채팅 인증/제한 부재 | 세션 sender, schema, direct room, 10초 5건 | spoof/격리/6번째/정지 4 passed |
| 오류·debug 노출 | 일반화 오류, 민감 로그 redaction | child logger redaction 확인 |

송금·신고·관리자는 독립 gate CONFIRMED 0.96이다. 송금은 중복 키와 잔액 보존, 신고는 10회 뒤 11번째 429, 관리자는 hide/suspend와 `product.hide`/`user.suspend` audit을 확인했다. Playwright-managed Chromium browser QA는 재개 실행과 visual A/B에서 필수 흐름을 PASS로 확인했다.

## 채팅 client 자산 교체

초기 Playwright 브라우저에서 `/socket.io/socket.io.js`는 400을 반환하고 `window.io`가 정의되지 않았다. 공식 `socket.io-client@4.8.1` tarball의 local `marketplace/static/vendor/socket.io.min.js`로 교체했다. package SHA-256은 `e39a4baa07488a5cfe10de424bc8646ed897f5dbd318312a852ff74570e47e01`, asset SHA-256은 `b0e735814f8dcfecd6cdb8a7ce95a297a7e1e5f2727a29e6f5901801d52fa0c5`이며 MIT license/notice를 함께 제공한다. local asset 200과 `window.io` 정의 뒤 global/direct browser chat은 PASS였다. 자산은 same-origin이므로 CSP 완화나 외부 런타임 의존성 추가는 없었다.
