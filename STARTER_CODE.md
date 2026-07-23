# Instructor starter provenance

- Upstream repository: https://github.com/ugonfor/secure-coding
- Pinned original commit: `f0dd4baac057f62315bb4850f05d18b7e60eb4be`
- Import method: clone the upstream repository to a temporary directory, check out the pinned commit, list the tracked tree with `git ls-tree -r --name-only HEAD`, then copy only those tracked files into this repository. The upstream `.git` directory is never copied.
- Provenance correction: a later verification found that the initial import had normalized `helloworld.py` line endings (the import commit stored an LF blob). A follow-up commit restores the exact upstream CRLF blob byte-for-byte and records a narrow line-ending policy in `.gitattributes`.

## Security-evaluation status

The starter is imported solely as the instructor baseline. Its weaknesses have **not yet been evaluated**. Any later vulnerability claim must be backed by a reproducible test and documented evidence.
