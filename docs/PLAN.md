# 개발 과정 요약

이 프로젝트는 강의 예제의 보안 약점을 재현 가능한 테스트로 확인하고 최소 수정으로 보완하는 순서로 진행했다.

1. 강의 자료와 스타터 출처를 로컬 전용으로 보관하고 public Git 범위를 분리했다.
2. 요구사항·위협 모델·보안 기준선을 작성했다.
3. 계정/세션, 상품/업로드/검색, 채팅, 데모 포인트 송금, 신고/관리자를 구현했다.
4. 블루프린트·보안 헤더·오류 처리를 통합했다.
5. 자동 테스트와 Playwright-managed Chromium 브라우저 흐름을 실제 실행했다.

검증 대상 코드 SHA는 `6882f58d3dec42ca8fda46027a2491c1a24d4292`다. 결과는 [test-results.md](test-results.md), 보안 전후 비교는 [security-change-log.md](security-change-log.md)에 기록한다.
