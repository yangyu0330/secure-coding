# Tiny Second-hand Shopping Platform

Flask와 Socket.IO로 만든 시큐어 코딩 수업용 중고거래 플랫폼입니다. 실제 결제나 외부 AI API가 아닌 **데모 포인트**만 사용합니다.

## 필수 기능

- 회원가입, 로그인/POST 로그아웃, 프로필·소개글·비밀번호 변경·최근 재인증
- 상품 등록·목록·상세·수정·삭제, 제목/설명 검색, JPEG/PNG 업로드
- 인증된 전체 채팅과 1:1 채팅
- 데모 포인트 송금과 원장
- 사용자·상품 신고, 관리자 검토·상품 숨김·사용자 정지·감사 로그

## 시작하기 (Windows PowerShell / WSL Ubuntu)

```powershell
git clone https://github.com/yangyu0330/secure-coding.git
Set-Location secure-coding
uv python install 3.12
uv venv --python 3.12
uv sync --all-groups --frozen
Copy-Item .env.example .env
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

생성된 문자열을 `.env`의 `SECRET_KEY=` 뒤에 넣습니다. 실제 secret은 저장소에 넣지 않습니다. WSL Ubuntu에서는 `uv python install 3.12 && uv venv --python 3.12 && uv sync --all-groups --frozen && cp .env.example .env`를 사용합니다.

```powershell
uv run flask --app app db upgrade
uv run flask --app app create-admin
uv run flask --app app run --host 127.0.0.1 --port 5000
```

`create-admin`은 사용자명과 비밀번호를 대화형으로 받습니다. 기본 관리자 계정이나 비밀번호는 제공하지 않습니다. Flask-SocketIO는 앱 팩토리에서 초기화되어 위 개발 서버로 HTTP/Socket.IO 연결을 함께 제공합니다.

## 운영 배포 경계

내장 개발 서버는 로컬 확인용입니다. 운영에서는 TLS를 종료하는 리버스 프록시 뒤에 배치해 HTTP를 HTTPS로 전환하고, Socket.IO도 같은 출처의 WSS로만 노출해야 합니다. `APP_ENV=production`에서는 Secure 쿠키와 HSTS가 활성화되며 `SECRET_KEY`의 환경변수 제공이 필수입니다.

기본 SQLite DB와 업로드 디렉터리는 애플리케이션 서비스 계정만 읽고 쓸 수 있도록 OS 권한을 제한합니다. 외부 DB로 교체할 경우 애플리케이션 전용 계정에는 해당 스키마의 필요한 CRUD 권한만 부여하고 관리자 권한은 부여하지 않습니다.

## 검증 명령

```powershell
uv run pytest --cov=marketplace --cov-report=term-missing --cov-fail-under=85
uv run ruff check .
uv run basedpyright --level error
uv run bandit -r marketplace -ll
PYTHONUTF8=1 PYTHONIOENCODING=utf-8 uv run pip-audit
uv lock --check
```

검증 대상 코드 SHA `38776631064db191923942b752357c7256756bf2`에서 자동 검증은 146 passed, line coverage 88.40%, Ruff PASS, BasedPyright 오류 0건, Bandit High/Medium/Low 0건(2,381 LOC), pip-audit 알려진 취약 의존성 0건, lock check 70 packages였다. 자세한 범위와 초기 수집/로캘 수정 기록은 [테스트 결과](docs/test-results.md)에 있다.

## 보안 원칙

- Argon2id 비밀번호 해시, 운영 secret 환경변수 강제, CSRF, 세션 회전·잠금·재인증
- SQLAlchemy ORM/바인딩, Jinja 자동 이스케이프, 소유자/관리자 권한 검사
- Pillow 실제 이미지 검증·재인코딩·웹 루트 밖 UUID 저장
- 채팅 인증·스키마·room 격리·10초 5개 제한, 일반화 오류와 민감 로그 마스킹

채팅 화면은 외부 CDN/Engine.IO endpoint를 런타임에 불러오지 않습니다. 공식 `socket.io-client@4.8.1`의 검증된 브라우저 자산을 `marketplace/static/vendor/socket.io.min.js`에 로컬 공급하며, 버전·SHA-256·MIT 라이선스/notice는 [보안 변경 기록](docs/security-change-log.md)에 기록했습니다.

## 문서

- [개발 전 과정 상세 보고서](docs/development-report.md)
- [요구사항 추적표](docs/requirements.md), [설계](docs/design.md), [위협 모델](docs/threat-model.md)
- [보안 변경 기록](docs/security-change-log.md), [테스트 계획](docs/test-plan.md), [테스트 결과](docs/test-results.md)
- [추가 보안 학습 및 잔여 위험](docs/security-study.md)
- [유지보수](docs/maintenance.md), [AI 활용 기록](docs/ai-usage.md), [스타터 출처](STARTER_CODE.md)

강의 PDF, 제출 PDF, 개인식별정보, `.env`, DB, 업로드, 로그와 캐시는 공개 Git에서 제외합니다.
