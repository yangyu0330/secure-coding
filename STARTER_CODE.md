# 강의 스타터 코드 출처

- 원본 저장소: https://github.com/ugonfor/secure-coding
- 고정한 원본 커밋: `f0dd4baac057f62315bb4850f05d18b7e60eb4be`
- 가져온 방법: 원본 저장소를 임시 디렉터리에 복제하고 고정 커밋으로 이동한 뒤, `git ls-tree -r --name-only HEAD`로 추적 파일을 확인하여 해당 파일만 이 저장소에 복사했다. 원본 `.git` 디렉터리는 복사하지 않았다.
- 출처 보정: 후속 검증에서 최초 가져오기 과정이 `helloworld.py`의 줄바꿈을 LF로 정규화한 사실을 확인했다. 후속 커밋에서 원본 CRLF 파일을 바이트 단위로 복구하고 `.gitattributes`에 제한된 줄바꿈 정책을 기록했다.

## 보안 평가 상태

스타터 코드는 강의 기준선으로만 가져왔으며 이후 수업 체크리스트에 따라 평가했다. 재현 가능한 발견 사항과 완화 조치는 `docs/security-baseline.md`, `docs/security-change-log.md`, `docs/test-results.md`에 기록했다. 증거가 보안 통제 누락이나 설계 위험만 입증하는 경우 실제 공격 성공으로 과장하지 않는다.
