# Environment baseline

Captured on 2026-07-24 (Asia/Seoul) before application implementation.

| Check | Command | Observed result |
| --- | --- | --- |
| Windows Python | `python --version` | Python 3.12.10 |
| Git | `git --version` | git version 2.51.0.windows.1 |
| GitHub CLI | `gh --version` | gh version 2.90.0 (2026-04-16) |
| WSL | `wsl --status`; `wsl -l -v` | Both commands exited nonzero; no usable distribution was available from this session and the Windows WSL subsystem reported it needs repair/restart. |

## Verification fallback

Do not force a system-level WSL change for this project. Local development uses Windows Python 3.12. Ubuntu compatibility will be verified in GitHub Actions using Ubuntu runners for Python 3.12 and 3.13.
