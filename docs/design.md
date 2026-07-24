# 시스템 설계

## 구성

```mermaid
flowchart LR
  Browser[브라우저] --> HTTP[Flask routes]
  Browser <-->|인증된 Socket.IO| Chat[chat handlers]
  HTTP --> Auth[auth]
  HTTP --> Product[products]
  HTTP --> Wallet[wallet]
  HTTP --> Moderation[reports and admin]
  Auth --> DB[(SQLite / SQLAlchemy)]
  Product --> DB
  Chat --> DB
  Wallet --> DB
  Moderation --> DB
  Product --> Files[웹 루트 밖 업로드 저장소]
```

`create_app()`이 auth, products, chat, wallet, moderation/admin 블루프린트와 CSRF, Flask-Login, SQLAlchemy, Socket.IO, 오류/보안 헤더를 초기화한다. 실제 결제·외부 API는 범위에서 제외한다.

## 데이터와 무결성

| 모델 | 핵심 규칙 |
| --- | --- |
| `User` | UUID, 정규화 고유 사용자명, Argon2id hash, `USER`/`ADMIN`, `ACTIVE`/`SUSPENDED`, 잔액·잠금·세션 버전 |
| `Product` | 판매자 FK, 제목·설명·양의 가격, 공개 상태. 수정/삭제는 판매자 또는 관리자 |
| `ChatMessage` | sender, optional recipient, `GLOBAL`/`DIRECT`; DB 제약으로 범위-수신자 관계 유지 |
| `WalletTransfer` | 양의 금액, 서로 다른 사용자, idempotency key의 고유성 |
| `Report` | `USER`/`PRODUCT` 대상, 사유, 열린 동일 신고 고유성, 상태 |
| `AuditLog` | 행위자·행위·대상·시각만 기록하고 비밀/원문은 저장하지 않음 |

## 신뢰 경계

| 경계 | 검증 |
| --- | --- |
| HTTP 폼/URL | 서버 측 길이·형식·범위, CSRF, 로그인, 소유권/관리자 확인 |
| Socket.IO | 활성 세션/세션 버전, 엄격한 event schema, 서버 결정 sender, room 격리, rate limit |
| DB | ORM/바인딩, FK·check·unique 제약, 송금 트랜잭션 |
| 이미지 | Pillow decode/verify, 크기·픽셀 제한, 재인코딩, UUID key, 웹 루트 밖 저장 |
| 설정/로그 | 운영 secret 환경변수, 안전한 쿠키, 일반화 오류, 민감 값 마스킹 |

## 채팅 클라이언트 자산

브라우저 채팅은 same-origin 정적 자산 `/static/vendor/socket.io.min.js`를 사용한다. 이는 공식 `socket.io-client@4.8.1` tarball에서 가져온 자산이며, package SHA-256은 `e39a4baa07488a5cfe10de424bc8646ed897f5dbd318312a852ff74570e47e01`, asset SHA-256은 `b0e735814f8dcfecd6cdb8a7ce95a297a7e1e5f2727a29e6f5901801d52fa0c5`다. MIT 라이선스와 notice는 각각 `marketplace/static/vendor/socket.io.LICENSE.txt`, `marketplace/static/vendor/socket.io.NOTICE.txt`에 보관한다. 외부 런타임 의존성이 없으므로 CSP를 완화하지 않았다.

강의 슬라이드 p.25~26은 기능, p.31은 보안 점검, p.35는 7개 최소 기능, p.36은 제출을 다룬다. 상세 추적은 [requirements.md](requirements.md)에 있다.
