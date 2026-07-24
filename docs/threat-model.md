# 위협 모델

| 자산/경계 | 위협 | 완화 |
| --- | --- | --- |
| 계정/세션 | credential stuffing, session fixation, suspended session | Argon2id, 실패 잠금, 세션 회전·version, 재인증 |
| 상품 | IDOR, XSS, SQL Injection | owner/admin 검사, autoescape, ORM/바인딩 |
| 업로드 | 위장 이미지, path traversal, metadata | Pillow verify, 제한, re-encode, UUID/private storage |
| 채팅 | 익명 연결, spoof, direct 누출, flood | 세션 기반 sender, schema, room 격리, rate limit |
| 송금 | 음수/자기/이중 지출 | 양수/타인/잔액, transaction, idempotency |
| 신고/관리자 | 남용, 권한 상승, 정지 우회 | 중복/일일 제한, role/reauth, session invalidation/audit |
| 오류/로그 | traceback·secret 노출 | generic errors, redaction, 운영 debug 비활성 |
