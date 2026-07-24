# Tiny Second-hand Shopping Platform 개발 전 과정 보고서

> 작성자: 27반 양유상  
> 과제명: Tiny Second-hand Shopping Platform  
> 공개 저장소: https://github.com/yangyu0330/secure-coding  
> 기준 기능 커밋: `068be4a`  
> Pull Request: https://github.com/yangyu0330/secure-coding/pull/3  
> PR 병합 커밋: `6740ca9`  
> 최종 검증: GitHub Actions CI 및 CodeQL 통과

## 0. 프로젝트 결과 요약

이 프로젝트는 Flask 기반의 소규모 중고거래 플랫폼이다. 회원가입과 프로필, 상품 등록·조회·검색·수정·삭제, 전체 및 1:1 실시간 채팅, 데모 포인트 송금, 사용자·상품 신고, 관리자 검토·상품 숨김·사용자 정지를 구현했다. 기능을 추가하는 데 그치지 않고, 각 기능의 입력 경계와 권한 경계를 서버에서 검증하고 자동 테스트와 CI로 재검증하는 것을 개발 원칙으로 삼았다.

최종 결과는 123개 파일, 초기 코드 대비 9,458줄 추가와 297줄 삭제 규모다. pytest 수집 기준 146개 테스트가 통과했고 line coverage는 88.40%로 설정한 85% 기준을 넘었다. Ruff, BasedPyright 오류 검사, Bandit, pip-audit, Python 3.12·3.13 CI와 CodeQL이 모두 통과했다. 공개 저장소에는 실행 방법, 환경변수 설정, 보안 설계, 위협 모델, 테스트 계획과 결과, 유지보수, AI 활용 기록을 함께 제공한다.

## 1. 요구사항 분석

### 1.1 과제 자료를 읽고 확인한 제출 조건

강의 슬라이드 p.25~26에서 계정, 상품, 전체·1:1 채팅, 신고·차단 요구를 확인했다. p.31에서는 입력 검증, CSRF, 비밀번호와 세션, XSS, 객체 소유권, 파일 업로드, 채팅 인증과 속도 제한, 오류와 로그를 보안 점검 항목으로 확인했다. p.35의 최소 기능은 회원가입, 상품 등록·조회, 사용자 간 소통, 악성 사용자·상품 차단, 사용자 간 송금, 상품 검색, 관리자 관리였다. p.36에서는 개발 전 과정 보고서 PDF와 공개 GitHub 저장소 링크를 제출하도록 요구했다.

검토에 사용한 원본은 `secure-coding-slide.v2.pdf` 36쪽과 `how-to-use-git.pdf` 14쪽이다. 재현성을 위해 두 파일의 SHA-256을 각각 `E9266692538E00287FBC336C1C310D94F41D89E58A2BFB090F13FF7B5C782B90`, `F4F9F3073362FAA62ADEF17824E1BEC511F84B95EE3B03AEAA1ADCB522FCC93B`로 확인했다. 강의 자료는 저작권과 제출 범위를 고려해 공개 저장소에 올리지 않았다.

### 1.2 요구사항을 검증 가능한 완료 조건으로 변환

| 구분 | 요구 기능 | 완료 조건 | 대표 검증 |
| --- | --- | --- | --- |
| 계정 | 가입·로그인·프로필 | 서버 입력 검증, Argon2id 저장, 세션 회전, 프로필 소유권 검사 | 정상 가입, 중복 이름, 오입력, 잠금, 타인 프로필 수정 403 |
| 상품 | 등록·조회·검색·수정·삭제 | 인증된 사용자만 쓰기, 판매자 또는 관리자만 변경, 가격·문자열·이미지 검증 | CRUD, 검색, IDOR, 위장 파일, 과대 이미지 |
| 소통 | 전체·1:1 실시간 채팅 | 연결 시 인증, 서버가 발신자 결정, 방 격리, 500자 제한, 속도 제한 | 위조 sender, 잘못된 schema, 수신자 격리, 여섯 번째 메시지 차단 |
| 송금 | 사용자 간 데모 포인트 이전 | 최근 재인증, 양의 정수, 자기 송금 금지, 원자성, 중복 요청 방지 | 잔액 부족, 중복 키, 동시 송금, 총액 보존 |
| 신고 | 사용자·상품 신고 | 로그인 필요, 사유 20~1,000자, 중복·일일 제한, 대상 존재 여부 은닉 | 중복 신고, 11번째 신고, 잘못된 대상의 동일 오류 |
| 관리자 | 신고 검토·상품 숨김·사용자 정지 | 관리자와 최근 재인증, 명시적 상태 전이, 모든 조치 감사 기록 | 일반 사용자 403, 만료 재인증, rollback, 세션 무효화 |
| 제출 | 실행 가능한 공개 저장소와 보고서 | README 실행 절차, 환경변수 예시, 자동화 검사, PDF 파일명 준수 | 새 환경 설치, CI, PDF 렌더링·텍스트 검사 |

요구사항 문장을 그대로 구현 목록으로 쓰지 않고, 성공 조건과 공격·오용 조건을 함께 정의했다. 예를 들어 “상품 수정”은 화면이 열리는 것만으로 완료하지 않고, 정상 소유자는 수정할 수 있고 다른 사용자가 UUID를 바꿔 요청하면 403으로 거부되어야 완료한 것으로 판단했다.

## 2. 개발 계획과 실제 진행 순서

### 2.1 작업 전략

기능별 수직 단위로 “설계 - 구현 - 단위 테스트 - 공격·오용 테스트 - 통합”을 반복했다. 데이터 모델과 공통 보안 기반을 먼저 만들고 계정, 상품, 채팅, 송금, 신고·관리자 순서로 확장했다. 각 단계가 끝날 때 커밋을 분리해 문제 발생 시 원인을 추적할 수 있게 했다.

| 순서 | 대표 커밋 | 수행 내용 | 단계 결과 |
| --- | --- | --- | --- |
| 1 | `c4a77f8`, `ef042ee` | 애플리케이션 팩토리, 설정, DB 모델, 세션, 보안 헤더, 로깅 기반 | 운영 secret 누락 시 fail-closed, 기본 보안 응답 확보 |
| 2 | `3c4c6c2` | 가입·로그인·로그아웃·프로필·비밀번호 변경·관리자 생성 | 계정 수명주기와 잠금·재인증 구현 |
| 3 | `f1bdeb0` | 상품 CRUD, 검색, 업로드 검증, 소유권 정책 | 필수 상품 흐름과 IDOR 방어 구현 |
| 4 | `ee894ae` | Socket.IO 전체·1:1 채팅, 이력, schema, 속도 제한 | 발신자 위조와 방 간 정보 유출 차단 |
| 5 | `8f8d2f7` | 데모 포인트 송금, 원장, idempotency, 조건부 차감 | 중복 송금과 경쟁 상태 방어 |
| 6 | `ae65d2c` | 신고, 관리자 검토, 숨김, 정지, 감사 로그 | 악성 사용자·상품 대응 흐름 구현 |
| 7 | `c793c23`, `10a9e47` | 전체 사용자 흐름 통합, CI 품질 gate | 기능 간 연결과 자동 회귀 검사 구축 |
| 8 | `1f61a9d`, `6882f58` | 브라우저 QA에서 발견한 Socket.IO 자산 오류와 UI 가독성 수정 | 실제 브라우저 전체 흐름 통과 |
| 9 | `3877663` 이후 | 타입 경계, 문서, 한글화, 잔여 위험 정리 | 제출 자료와 원격 CI·CodeQL 통과 |

### 2.2 단계별 의사결정

초기에는 한 파일에 기능을 계속 추가하는 대신 애플리케이션 팩토리와 Blueprint 구조를 선택했다. 인증, 상품, 채팅, 송금, 신고를 분리하면 기능별 권한 정책과 테스트 fixture를 독립적으로 관리할 수 있기 때문이다. DB 작업은 route 안에 흩뿌리지 않고 service 함수가 트랜잭션 단위를 담당하도록 했다. 사용자 입력을 받는 route·Socket.IO·파일 업로드·CLI는 모두 신뢰하지 않는 경계로 보고 파싱과 검증을 거친 뒤 service에 전달했다.

## 3. 시스템 설계

### 3.1 기술 스택을 선택한 이유

| 기술 | 선택 이유 | 보안상 고려 |
| --- | --- | --- |
| Python 3.12·3.13 | 수업 환경에서 재현 가능하고 타입 검사·테스트 도구가 풍부함 | 두 버전 CI로 환경 차이 확인 |
| Flask | 작은 플랫폼을 Blueprint 단위로 분리하기 적합 | 운영 debug 비활성, secret 필수, 보안 헤더 직접 설정 |
| SQLAlchemy·Alembic | ORM 바인딩과 명시적 schema migration 제공 | 문자열 SQL 조합 방지, 제약조건을 DB에도 적용 |
| Flask-WTF | 폼 검증과 전역 CSRF 보호 제공 | 모든 상태 변경 POST에서 CSRF 확인 |
| Flask-SocketIO | 인증 세션과 연결된 실시간 채팅 구현 | 연결·메시지마다 활성 사용자와 schema 재검증 |
| argon2-cffi | 메모리 경성 Argon2id 비밀번호 해시 | 평문과 복호 가능한 형태를 저장하지 않음 |
| Pillow | 이미지의 실제 decode·verify·재인코딩 가능 | 확장자와 Content-Type만 신뢰하지 않음 |
| SQLite | 과제용 단일 노드에서 설치 없이 재현 가능 | 트랜잭션 사용, 운영 확장 시 PostgreSQL 전환 필요 |
| uv | lockfile 기반 빠르고 동일한 의존성 설치 | `uv lock --check`와 pip-audit로 공급망 변경 확인 |

### 3.2 구성요소와 신뢰 경계

브라우저는 HTTP 폼과 Socket.IO payload를 서버로 보낸다. 이 값은 조작 가능하므로 서버가 사용자 ID, 판매자 ID, 발신자 ID, 관리자 역할을 다시 결정한다. Flask route는 형식·길이·범위와 CSRF를 확인하고 service에 명령을 전달한다. service는 현재 DB 상태와 권한을 확인하고 하나의 트랜잭션으로 변경한다. DB와 업로드 저장소는 웹에서 직접 접근할 수 없는 private 경로에 두며, 이미지 제공 시 저장 키를 UUID와 허용 확장자로 다시 파싱한다.

`create_app()`은 환경 설정을 읽고 SQLAlchemy, LoginManager, CSRF, Socket.IO를 초기화한 뒤 auth, products, chat, wallet, moderation, admin Blueprint를 등록한다. 마지막으로 generic 오류 처리, 민감정보 제거 logging filter, CSP·X-Frame-Options·X-Content-Type-Options·Referrer-Policy를 응답에 적용한다. production 환경에서는 임시 secret 사용을 거부하고 Secure 쿠키와 HSTS를 활성화한다.

### 3.3 데이터 모델

| 모델 | 핵심 필드·제약 | 사용 목적 |
| --- | --- | --- |
| `User` | UUID, 정규화 username unique, Argon2id hash, role, status, point balance, 실패 횟수, 잠금 시각, session version | 인증, 역할·상태, 송금 잔액과 세션 무효화 |
| `Product` | UUID, seller FK, title, description, price, image key, hidden | 판매자 소유 상품과 관리자 숨김 |
| `ChatMessage` | sender FK, optional recipient FK, GLOBAL 또는 DIRECT 제약, body | 전체·1:1 대화 이력 |
| `WalletTransfer` | sender·recipient FK, amount, scoped idempotency key unique | 변경 불가능한 포인트 원장과 중복 방지 |
| `Report` | reporter, target type·UUID, reason, status, resolver | 사용자·상품 신고와 처리 상태 |
| `AuditLog` | actor, action, entity type·ID, timestamp | 신고 생성과 관리자 조치의 추적 |

애플리케이션 검증만 믿지 않고 DB 제약을 두 번째 방어선으로 사용했다. 예를 들어 음수 잔액, 전체 채팅에 수신자가 존재하는 상태, 동일 신고자의 열린 중복 신고가 DB 수준에서도 저장되지 않도록 했다.

## 4. 핵심 기능 구현 과정

### 4.1 계정과 세션

사용자명은 앞뒤 공백을 제거하고 소문자로 정규화한 뒤 허용 길이와 문자 형식을 검사한다. 비밀번호는 12~128자로 제한하고 Argon2id hash만 저장한다. 로그인 성공 시 기존 세션을 비우고 사용자 ID와 `session_version`을 새로 기록해 세션 고정을 방어한다. 존재하지 않는 사용자에도 dummy hash 검증을 수행하고 잘못된 사용자명과 비밀번호에 동일한 응답을 사용해 계정 열거 단서를 줄였다.

5회 실패하면 15분 잠그며 IP 기반 실패 제한도 함께 둔다. 비밀번호 변경, 관리자 기능, 송금은 10분 이내 재인증을 요구한다. 비밀번호 변경 또는 사용자 정지 시 `session_version`을 증가시켜 이미 발급된 세션을 다음 요청에서 무효화한다. 로그아웃은 GET이 아니라 CSRF가 적용되는 POST만 허용한다.

### 4.2 상품과 이미지 업로드

상품 쓰기 route는 로그인 여부를 먼저 확인하고, 수정·삭제 시 DB에서 읽은 `seller_id`와 현재 사용자 ID를 서버에서 비교한다. 클라이언트가 보낸 판매자 ID는 사용하지 않는다. 제목, 설명, 가격은 WTForms와 service 경계에서 길이·필수 여부·숫자 범위를 검증하고 Jinja 자동 이스케이프를 유지한다.

이미지는 최대 3 MiB, 최대 1,200만 픽셀의 JPEG·PNG만 허용한다. 파일명과 Content-Type만 확인하지 않고 Pillow로 실제 decode와 verify를 수행한다. 이미지 컨테이너 뒤에 추가 데이터가 붙었는지 검사하고 metadata를 제거한 새 이미지로 재인코딩한다. 저장 파일명은 서버가 만든 product UUID 기반 키이며 웹 루트 밖 private 디렉터리에 저장한다. 업로드 실패나 DB rollback 때 고아 파일이 남지 않도록 저장·삭제 순서도 테스트했다.

### 4.3 전체·1:1 실시간 채팅

Socket.IO 연결 시 세션에서 사용자를 다시 조회하고 ACTIVE 상태가 아니면 연결을 거부한다. 메시지 payload가 `sender`를 포함해도 신뢰하지 않으며, 서버가 현재 세션 사용자를 발신자로 사용한다. 전체 메시지는 global room으로, 직접 메시지는 발신자와 수신자의 user room으로만 전송한다. 수신자가 존재하지 않거나 정지 상태이거나 자기 자신이면 저장하지 않는다.

본문은 문자열 1~500자로 제한하고 예상하지 않은 필드는 거부한다. 10초 동안 사용자당 최대 5개만 허용한다. 브라우저에서는 `innerHTML` 대신 `textContent`로 출력해 저장된 스크립트 문자열도 코드로 실행되지 않게 했다. 채팅 이력은 최근 100개로 제한하고 1:1 이력 쿼리는 인증 사용자와 상대방 사이의 양방향 메시지만 반환한다.

### 4.4 데모 포인트 송금

과제의 송금은 실제 결제가 아닌 데모 포인트 이전으로 명확히 표시했다. 요청은 최근 재인증, 양의 정수 금액, 활성 수신자, 자기 송금 금지 조건을 통과해야 한다. `sender_id + client idempotency key`를 unique 키로 예약한 뒤 조건부 UPDATE로 잔액이 충분할 때만 차감한다. 차감, 수취인 증가, 원장 기록을 하나의 트랜잭션으로 묶어 중간 실패 시 모두 rollback한다.

같은 사용자가 같은 키를 다시 보내면 기존 결과를 반환하고 잔액을 다시 움직이지 않는다. 서로 다른 사용자가 같은 client key를 사용하는 것은 독립 요청으로 처리한다. 동시에 두 요청이 같은 잔액을 경쟁하는 테스트에서는 한 요청만 성공하고 음수 잔액이나 포인트 생성이 발생하지 않음을 확인했다.

### 4.5 신고와 관리자 기능

신고 대상은 USER 또는 PRODUCT allowlist만 허용하고 UUID 형식, 사유 20~1,000자를 검사한다. 잘못된 UUID, 존재하지 않는 대상, 자기 자신 신고는 모두 일반화된 `report_rejected`로 처리해 대상 존재 여부를 노출하지 않는다. 같은 신고자가 같은 대상에 대해 열린 신고를 중복 생성할 수 없고 UTC 하루 최대 10건으로 제한한다.

관리자 목록과 조치는 ADMIN 역할과 최근 재인증을 모두 요구한다. 신고 상태는 OPEN에서 RESOLVED 또는 DISMISSED로만 이동한다. 상품 숨김과 사용자 정지는 명시적 action만 수행하며 mass assignment를 사용하지 않는다. 자기 자신 정지는 거부한다. 관리자 변경과 AuditLog 추가를 같은 트랜잭션으로 처리해 audit 저장이 실패하면 대상 변경도 rollback한다.

## 5. 보안 약점 발견과 수정 기록

| 발견한 문제 | 위험 분석 | 적용한 변경 | 확인 방법 |
| --- | --- | --- | --- |
| 초기 코드의 하드코딩 secret | 저장소 유출 시 세션 위조 가능 | production은 환경변수 secret이 없으면 시작 거부, `.env` 제외 | production config fail-closed 테스트 |
| 안전하지 않은 비밀번호 처리 가능성 | 평문·빠른 hash 유출 시 계정 탈취 | Argon2id와 고유 salt, dummy verify, 민감값 로그 제외 | hash 형식, 동일 비밀번호의 다른 hash, 로그인 테스트 |
| 상태 변경 요청의 CSRF 위험 | 사용자가 의도하지 않은 수정·송금·관리 조치 | Flask-WTF 전역 CSRF, 로그아웃도 POST 전용 | 토큰 없는 계정·상품·송금·관리 POST 거부 |
| 클라이언트 ID를 신뢰할 가능성 | IDOR로 타인 상품·프로필 변경 | DB 객체의 소유자와 세션 사용자를 서버 비교 | 타인 UUID 수정 요청 403 |
| 문자열과 채팅의 XSS | 스크립트가 다른 사용자 브라우저에서 실행 | Jinja autoescape, DOM `textContent`, CSP | 검색·상품·채팅 공격 문자열 회귀 테스트 |
| 이미지 확장자만 검사하는 업로드 | 위장 파일, 경로 조작, 이미지 폭탄 | decode·verify, byte·pixel 제한, trailing data 거부, 재인코딩, UUID 저장 | 잘못된 형식·과대·polyglot·경로 입력 테스트 |
| 채팅 발신자와 room을 클라이언트가 결정 | 신원 위조와 1:1 메시지 유출 | 세션 발신자, 서버 room, 활성 수신자 검증 | sender 필드 거부, 제3자 미수신 확인 |
| 송금의 중복 요청·경쟁 상태 | 이중 차감, 음수 잔액, 포인트 생성 | scoped idempotency, 조건부 차감, 단일 트랜잭션 | 재전송·동시성·총액 보존 테스트 |
| 상세 오류와 로그의 민감정보 | secret·세션·DB 구조 노출 | generic 404/500과 redacting logging filter | child logger와 다양한 민감 키 회귀 테스트 |
| 신고·관리 조치 추적 부족 | 남용과 관리자 오조치 조사 불가 | 신고 제한, 명시적 상태 전이, AuditLog | 중복·일일 제한, 조치·rollback 테스트 |

보안 변경은 “기능이 작동한다”는 테스트와 “공격 입력이 실패한다”는 테스트를 한 쌍으로 작성했다. 예를 들어 정상 상품 수정 성공과 타인 상품 수정 403, 정상 채팅 전달과 sender 위조 무저장, 정상 송금과 중복·동시 요청 무변경을 함께 검증했다.

## 6. 개발 중 발생한 문제와 해결 과정

### 6.1 pytest fixture 수집 오류

첫 전체 테스트 수집에서는 fixture plugin을 package 접두어 없이 지정해 collection error가 발생했다. 실패 로그에서 import 위치를 확인한 뒤 `tests.test_products_crud`로 최소 수정했다. 일부 테스트만 우회 실행하지 않고 전체 수집을 다시 수행해 당시 143개, 기능 추가 후 최종 146개 통과를 확인했다.

### 6.2 Windows 한국어 경로에서 pip-audit 출력 오류

초기 pip-audit 실행은 의존성 취약점 때문이 아니라 Windows 한국어 경로와 활성 code page 사이의 UTF-8 decode 차이로 중단됐다. 의존성 버전을 임의로 바꾸지 않고 `PYTHONUTF8=1`, `PYTHONIOENCODING=utf-8` 환경에서 같은 lockfile을 다시 검사했다. 그 결과 알려진 취약 제3자 의존성이 0건임을 확인했다. 로컬 프로젝트 자체는 PyPI 배포 패키지가 아니므로 감사 대상에서 건너뛴다는 도구의 제한도 보고서에 명시했다.

### 6.3 실제 브라우저에서 Socket.IO client 400 오류

자동 테스트 뒤 실제 Chromium으로 채팅 화면을 열었을 때 기존 `/socket.io/socket.io.js` 요청이 400을 반환하고 `window.io`가 정의되지 않는 문제가 나타났다. 서버와 client 버전·제공 경로를 확인한 뒤 공식 `socket.io-client@4.8.1` 자산을 same-origin local vendor 파일로 고정했다. package와 자산 SHA-256, MIT license와 notice를 함께 기록했다. 외부 CDN을 추가하지 않아 CSP를 완화하지 않았고, 수정 후 전체·1:1 채팅을 두 브라우저 세션으로 다시 확인했다.

## 7. 테스트 계획과 최종 결과

### 7.1 테스트 구성

소스에 작성된 `test_` 함수는 108개이며 parameterization과 fixture 조합으로 pytest가 146개 사례를 수집한다.

| 테스트 영역 | 소스 테스트 함수 | 대표 검증 |
| --- | ---: | --- |
| 계정·인증 | 20 | 가입, 정규화, 로그인 응답 동일화, 5회 잠금, 재인증, 세션 회전 |
| 기반 설정·모델·로그 | 17 | production fail-closed, 보안 헤더, DB 제약, session version, 로그 redaction |
| 상품 CRUD·업로드 | 20 | 접근 제어, IDOR, 검색, 가격, 이미지 검증, rollback |
| 채팅·이력 | 13 | 연결 인증, sender 위조, schema, room 격리, rate limit, 안전한 DOM |
| 송금 | 14 | 파싱, 원자성, idempotency, 동시성, HTTP 접근 제어 |
| 신고·관리자 | 23 | 대상 은닉, 중복·일일 제한, 상태 전이, 숨김·정지, audit rollback |
| 통합·초기 코드 특성 | 9 | 필수 화면 연결, 한글 UI, 안전한 오류, 초기 취약점 증거 |

### 7.2 실행한 품질 gate

| 검사 | 명령 또는 기준 | 최종 결과 |
| --- | --- | --- |
| lockfile | `uv lock --check` | 70 packages, PASS |
| 정적 스타일 | `uv run --frozen ruff check .` | PASS |
| 타입 | `uv run --frozen basedpyright --level error` | 오류 0건 |
| SAST | `uv run --frozen bandit -r marketplace` | High·Medium·Low 0건, 2,381 LOC |
| 의존성 | `uv run --frozen pip-audit` | 알려진 취약 제3자 의존성 0건 |
| 단위·통합 | `uv run --frozen pytest ... --cov-fail-under=85` | 146 passed |
| coverage | line coverage 기준 | 88.40%, 기준 85% 통과 |
| 원격 호환성 | GitHub Actions Python 3.12·3.13 | 두 job 모두 PASS |
| 보안 분석 | GitHub CodeQL Python | PASS |

coverage 숫자만 높이기 위해 단순 getter를 실행한 것이 아니라, 인증 실패, 권한 우회, rollback, 경쟁 상태, 민감정보 노출처럼 위험도가 높은 분기를 우선 테스트했다. 88.40%는 품질을 판단하는 한 지표이며 미실행 코드가 안전하다는 의미로 사용하지 않았다.

### 7.3 실제 브라우저 QA

Playwright-managed Chromium에서 사용자 A와 B, 관리자 세션을 분리해 테스트했다. A/B 전체 채팅과 직접 채팅 격리, 1,200 포인트 송금 후 98,800·101,200 잔액과 양쪽 history, 사용자·상품 신고, 관리자 상품 숨김과 사용자 정지, 정지된 기존 세션 redirect, 검색 XSS 문자열, 존재하지 않는 페이지의 generic 404를 확인했다. 12개의 중간 화면 캡처와 visual A/B 비교에서 레이아웃 잘림과 기능 오류가 없음을 확인했다.

브라우저에서 동일 idempotency 키 송금을 반복해 실제 잔액을 다시 변경하는 위험한 시도는 하지 않았다. 이 경계는 격리된 테스트 DB의 자동화 idempotency·동시성 테스트로 검증했다. 실제 데이터 변경을 최소화하면서도 자동 테스트와 브라우저 QA의 역할을 분리한 것이다.

## 8. CI/CD와 GitHub 공개 과정

PR은 `agent/korean-localization` 브랜치에서 `main`을 대상으로 생성했다. CI는 lockfile 확인, frozen 의존성 설치, Ruff, BasedPyright error gate, Bandit medium/high gate, pip-audit, coverage 85% 테스트를 Python 3.12와 3.13에서 실행한다. CodeQL은 별도 workflow로 Python 데이터 흐름을 분석한다. action은 버전 tag만 쓰지 않고 검토한 commit SHA로 고정해 공급망 변경 가능성을 줄였다. Dependabot 설정으로 Python과 GitHub Actions 업데이트를 추적한다.

최종 원격 검증에서 Python 3.12와 3.13 CI, CodeQL이 모두 통과했다. PR #3을 검사 통과 후 `main`에 병합했다. 공개 저장소의 README에는 Windows PowerShell 기준 설치, `.env` 설정, DB migration, 관리자 생성, 서버 실행, 전체 검사 명령을 작성했다.

## 9. 유지보수 계획과 잔여 위험

### 9.1 운영·유지보수 절차

- 의존성 변경 시 `uv.lock`을 함께 검토하고 lock, Ruff, BasedPyright, Bandit, pip-audit, pytest를 전부 재실행한다.
- schema 변경은 Alembic migration으로만 적용하고 적용 전 DB 백업과 rollback 절차를 확인한다.
- DB, 업로드, 로그는 공개 경로와 저장소에서 제외하고 서비스 계정 전용 OS 권한으로 보관한다.
- secret 노출 시 Git 이력 삭제만으로 끝내지 않고 즉시 교체, 기존 세션 무효화, 로그와 영향 범위 조사를 수행한다.
- 신고 처리, 상품 숨김, 사용자 정지는 AuditLog로 정기 검토한다. password, token, session, CSRF 값과 원문 채팅·신고 사유는 운영 로그에 남기지 않는다.
- production은 TLS reverse proxy에서 HTTPS와 WSS를 강제하고 허용 Host, 프록시 신뢰 범위, 인증서 자동 갱신을 설정한다.

### 9.2 숨기지 않은 잔여 위험

| 우선순위 | 현재 한계 | 과제 범위 판단 | 운영 전 개선 |
| --- | --- | --- | --- |
| P1 | 로그인·채팅 rate limiter가 인메모리 | 단일 프로세스에서는 검증됨 | Redis 공유 제한과 reverse proxy 제한 |
| P1 | HTTPS/WSS와 Host 제한이 배포 계층 의존 | 앱은 Secure 쿠키·HSTS 준비 | TLS 종단, Trusted Hosts, 인증서 갱신 |
| P1 | 관리자 MFA 미구현 | 최근 재인증·세션 무효화는 구현 | 관리자 MFA와 복구 코드 |
| P2 | SQLite의 다중 서버 쓰기 한계 | 단일 노드 과제에 적합 | PostgreSQL 전환, 격리·재시도 테스트 |
| P2 | 이미지 재인코딩은 악성코드 탐지 아님 | 허용 이미지 공격면은 축소 | 격리 저장, malware scan, 보관 정책 |
| P3 | 중앙 불변 감사 로그와 실시간 경보 없음 | 로컬 audit으로 사후 확인 | 중앙 SIEM, 실패 로그인·권한 오류 경보 |

공식 OWASP Password Storage, Session Management, IDOR Prevention, File Upload Cheat Sheet, Flask Security Considerations, SQLite Atomic Commit 문서를 구현과 대조했다. 이 자료는 프로젝트가 완전히 안전하다고 주장하기 위한 것이 아니라, 선택한 통제의 근거와 남은 한계를 구분하는 데 사용했다.

## 10. AI 도구 활용과 사람의 검증

AI는 요구사항을 기능·보안·검증 항목으로 분해하고, 위협 시나리오, 테스트 이름, 코드 리뷰 질문, 문서 구조의 초안을 만드는 데 사용했다. 예를 들어 “클라이언트가 sender ID를 바꾸면 어떻게 되는가”, “같은 송금 요청이 재전송되면 잔액이 두 번 차감되는가”, “관리자 audit 저장이 실패하면 대상 변경도 rollback되는가” 같은 오용 사례를 생성해 테스트 후보로 검토했다.

AI 제안을 바로 정답으로 사용하지 않고 다음 절차를 적용했다.

1. 강의 슬라이드와 체크리스트에 실제 요구가 있는지 확인했다.
2. 현재 코드와 충돌하거나 과제 범위를 벗어나는 제안은 제외했다.
3. 채택한 변경에는 정상·실패 테스트를 추가했다.
4. 명령 출력과 브라우저 결과가 없는 수치나 성공 주장은 기록하지 않았다.
5. 보안 권고는 OWASP·Flask·SQLite 공식 문서와 대조했다.
6. 최종 결과는 사람이 Git diff, 전체 테스트, CI와 렌더링된 PDF를 직접 확인했다.

AI는 개발자를 대신해 결과를 보증하는 도구가 아니라, 빠뜨릴 수 있는 질문을 넓히는 보조 검토자로 사용했다. 최종 판단과 제출 책임은 작성자에게 있다.

## 11. 재현 방법과 제출 결과물

Windows PowerShell에서 Python 3.12와 uv를 준비한 뒤 저장소 루트에서 다음 순서로 실행할 수 있다.

1. `uv sync --all-groups --frozen`
2. `.env.example`을 참고해 `.env` 작성
3. `uv run flask --app app.py db upgrade`
4. `uv run flask --app app.py create-admin`
5. `uv run flask --app app.py run`
6. 브라우저에서 `http://127.0.0.1:5000` 접속

검증은 `uv lock --check`, `uv run --frozen ruff check .`, `uv run --frozen basedpyright --level error`, `uv run --frozen bandit -r marketplace`, `uv run --frozen pip-audit`, `uv run --frozen pytest --cov=marketplace --cov-report=term-missing --cov-fail-under=85` 순서로 재현할 수 있다.

최종 제출물은 `[WHS][secure-coding][27반]양유상(3417).pdf`이며 공개 저장소는 https://github.com/yangyu0330/secure-coding 이다. 저장소에는 `.env`, 실제 DB, 업로드 이미지, 제출 PDF, 강의 원본, 개인 비밀정보를 포함하지 않았다.

## 12. 결론

이번 과제에서 가장 중요하게 배운 점은 보안 기능을 별도 체크박스로 마지막에 붙이는 것이 아니라, 요구사항을 완료 조건으로 바꾸는 순간부터 정상 흐름과 공격 흐름을 함께 설계해야 한다는 것이다. 소유권 검사는 UUID를 숨기는 것으로 대체할 수 없고, 송금은 화면 검증이 아니라 DB 트랜잭션과 동시성으로 보장해야 하며, 채팅은 클라이언트가 보내는 신원을 신뢰해서는 안 된다.

최종적으로 필수 기능, 보안 변경 기록, 자동 테스트, 브라우저 QA, 원격 CI·CodeQL, 실행 문서, 유지보수와 잔여 위험까지 하나의 제출 결과물로 연결했다.
