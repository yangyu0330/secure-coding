# 유지보수

- DB/업로드/로그는 공개 Git에 넣지 않고, SQLite 백업·복구는 복제본에서만 검증한다.
- 운영 DB·업로드 경로는 서비스 계정만 접근하도록 제한하고, 외부 DB 계정에는 필요한 스키마 CRUD 권한만 부여한다.
- 운영 reverse proxy는 HTTP를 HTTPS로 전환하고 Socket.IO를 같은 출처의 WSS로만 노출한다.
- secret 노출이 의심되면 즉시 교체하고 세션을 무효화하며 영향 범위를 기록한다.
- 신고·hide·suspend는 audit log로 검토하되 password/token/session/CSRF/원문 신고·채팅을 로그나 캡처에 넣지 않는다.
- 의존성이나 애플리케이션 경계를 바꾼 경우 `uv lock --check`, pytest, Ruff, `basedpyright --level error`, Bandit, pip-audit를 재실행한다.
- migration 전 revision/backup을 기록하고, 실패 시 검증한 restore 경로를 사용한다.
