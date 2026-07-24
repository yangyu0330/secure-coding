# 개발 환경 기준선

애플리케이션 구현 전인 2026-07-24(Asia/Seoul)에 기록했다.

| 점검 항목 | 명령 | 확인 결과 |
| --- | --- | --- |
| Windows Python | `python --version` | Python 3.12.10 |
| Git | `git --version` | git version 2.51.0.windows.1 |
| GitHub CLI | `gh --version` | gh version 2.90.0 (2026-04-16) |
| WSL | `wsl --status`; `wsl -l -v` | 두 명령 모두 0이 아닌 종료 코드를 반환했다. 이 세션에서는 사용할 수 있는 배포판이 없었고 Windows WSL 하위 시스템이 복구 또는 재시작이 필요하다고 표시했다. |

## 검증 대체 경로

이 프로젝트 때문에 시스템 수준의 WSL 변경을 강제하지 않는다. 로컬 개발에는 Windows Python 3.12를 사용하며, README에는 깨끗한 Python 3.12 환경을 위한 동일한 WSL Ubuntu 초기화 명령을 제공한다.
