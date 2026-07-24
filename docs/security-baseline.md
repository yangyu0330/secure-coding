# 스타터 보안 기준선

강의 예제에서 확인한 개선 대상은 평문/취약 비밀번호 저장 가능성, 코드 내 secret, CSRF 부재, SQL/XSS/IDOR/입력 검증 부족, 파일 업로드 검증 부족, 채팅 인증·속도 제한 부족, debug 오류 노출이다. 이 저장소는 각 항목을 [security-change-log.md](security-change-log.md)의 최소 수정과 테스트로 연결한다. 확인하지 않은 취약점의 공격 성공은 주장하지 않는다.
