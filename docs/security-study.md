# 추가 보안 학습 및 잔여 위험

## 공식 권고와 구현 연결

| 학습한 원칙 | 프로젝트 적용 | 검증 근거 |
| --- | --- | --- |
| 비밀번호는 평문·일반 해시가 아니라 메모리 경성 비밀번호 해시로 저장 | `argon2-cffi`의 Argon2id 해시만 저장하고 평문은 즉시 폐기 | 동일 비밀번호의 서로 다른 해시, 올바른/잘못된 비밀번호 검증 테스트 |
| 인증 뒤 세션을 새로 만들고 전체 세션을 HTTPS로 보호 | 로그인 시 세션을 비우고 `session_version`을 결합, 운영 Secure/HttpOnly/SameSite 쿠키와 HSTS 적용 | 세션 고정 방어, 비밀번호 변경·사용자 정지 뒤 이전 세션 무효화 테스트 |
| UUID는 추측 난이도만 높일 뿐 객체 단위 인가를 대신하지 않음 | 상품 수정·삭제, 프로필 수정, 관리자 기능에서 소유자 또는 역할을 서버에서 다시 확인 | 다른 사용자의 UUID로 수정·삭제 시 403을 확인하는 IDOR 회귀 테스트 |
| 업로드는 확장자와 Content-Type만 신뢰하지 않고 내용·크기·저장 위치를 검증 | JPEG/PNG allowlist, Pillow decode/verify, 픽셀·바이트 제한, 재인코딩, 임의 UUID 이름, 웹 루트 밖 저장 | 정상 이미지와 위장 파일·과대 이미지·경로 조작 테스트 |
| 상태 변경 요청에는 CSRF 방어가 필요 | Flask-WTF 전역 CSRF와 POST 전용 로그아웃·관리자 조치 적용 | 토큰 없는 상태 변경 요청 거부 테스트 |
| XSS는 출력 인코딩과 CSP를 함께 적용 | Jinja 자동 이스케이프, 채팅 DOM `textContent`, same-origin 자산, 엄격한 CSP | 스크립트 문자열 검색·채팅 렌더링과 보안 헤더 테스트 |
| 여러 잔액 변경은 하나의 원자적 트랜잭션으로 처리 | 조건부 차감, 수취인 증가, 원장 추가, idempotency 예약을 한 트랜잭션으로 처리 | 중복 키 재전송·동시 송금·총액 보존 테스트 |

## 잔여 위험과 우선순위

| 우선순위 | 잔여 위험 | 현재 판단 | 운영 전 개선 |
| --- | --- | --- | --- |
| P1 | 인메모리 로그인·채팅·신고 제한은 프로세스 재시작 시 초기화되고 여러 인스턴스가 공유하지 못함 | 단일 프로세스 수업용 범위에서는 동작하지만 분산 배포에는 부족 | Redis 같은 공유 저장소 기반 제한과 프록시 단 제한을 함께 적용 |
| P1 | HTTPS/WSS와 `Trusted Hosts`는 배포 계층에 의존 | 애플리케이션은 Secure 쿠키·HSTS를 준비하지만 개발 서버 자체는 TLS 종단점이 아님 | 신뢰 프록시를 명시하고 HTTPS 강제, 허용 Host 제한, 인증서 자동 갱신 구성 |
| P1 | 관리자 계정이 비밀번호 한 요소에 의존 | 최근 재인증과 세션 무효화는 있으나 탈취 비밀번호에 대한 추가 요소가 없음 | 관리자 MFA와 복구 코드, 중요 조치 재확인 도입 |
| P2 | SQLite는 단일 노드·제한된 동시 쓰기에 적합 | 트랜잭션 원자성은 확보했지만 다중 서버 확장에는 부적합 | PostgreSQL로 전환하고 격리 수준·재시도·교착 상태 테스트 추가 |
| P2 | 이미지 재인코딩은 일반 파일 공격을 줄이지만 악성 콘텐츠 탐지 시스템은 아님 | 허용 이미지 형식만 다루는 과제 범위에는 적합 | 운영에서는 저장 격리, 악성코드 검사, 보관 기간·용량 정책 추가 |
| P3 | 감사 로그가 주요 관리자 조치를 기록하지만 중앙 모니터링·경보는 없음 | 사후 확인은 가능하지만 실시간 탐지는 제한됨 | 변경 불가능한 중앙 로그, 실패 로그인·권한 오류 경보와 보존 정책 추가 |

## 추가 학습 출처

- [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html): Argon2id 같은 적응형 비밀번호 해시와 salt 사용
- [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html): 전체 세션의 HTTPS 보호와 Secure 쿠키
- [OWASP IDOR Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Insecure_Direct_Object_Reference_Prevention_Cheat_Sheet.html): UUID와 별개인 객체 단위 접근 제어
- [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html): 형식·내용·크기·저장 위치·권한 검증
- [Flask Security Considerations](https://flask.palletsprojects.com/en/stable/web-security/): CSRF, CSP, HSTS, 쿠키 속성과 리소스 제한
- [SQLite Atomic Commit](https://www.sqlite.org/atomiccommit.html): 트랜잭션의 전부 성공 또는 전부 롤백 보장

공식 자료는 현재 구현이 “완전한 보안”임을 증명하는 용도가 아니라, 선택한 통제의 근거와 남은 한계를 구분하기 위해 사용했다.
