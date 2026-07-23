# Tiny Second-hand Shopping Platform

## Objective

Complete a Flask-based second-hand shopping platform by reproducing and fixing security weaknesses in the instructor starter while delivering the seven required slide features and a verifiable end-to-end development process.

## Constraints

- Use a public repository whose default branch is `main`.
- Do not publish course PDFs, submission PDFs, environment variables, databases, uploaded images, or personal information in Git history.
- Use Python 3.12 as the baseline and pass Ubuntu CI on Python 3.12 and 3.13.
- Use Flask 3.1, SQLAlchemy ORM, Flask-Login, Flask-WTF, Flask-SocketIO, Argon2id, Pillow, and pytest.
- Exclude real-money transactions, external AI APIs, OAuth, email verification, and always-on cloud deployment.
- Complete every implementation unit only after test-first work, independent verification, real-surface QA, and evidence capture.

## Work plan

- **T01**: Isolate course material locally and prepare the GitHub repository, project plan, and starter provenance.
- **T02**: Create a requirements traceability matrix, threat model, design, design system, and secure Flask foundation.
- **T03**: Implement accounts, sessions, reauthentication, profiles, and administrator creation.
- **T04**: Implement product CRUD, search, and safe image upload.
- **T05**: Implement authenticated public/direct chat with chat rate limiting.
- **T06**: Implement demo-point transfers with atomicity, duplicate prevention, and reauthentication.
- **T07**: Implement reports, administrator review, hiding, suspension, and audit logs.
- **T08**: Integrate the UI, responsive states, accessibility, security headers, and error handling.
- **T09**: Complete automated tests, security checks, CI, CodeQL, and Dependabot configuration.
- **T10**: Complete the README, full development-process documentation, security-change log, and AI-use log.

## Final verification wave

- **V01**: Finish real browser functional QA and visual QA at 375/768/1280, then fix every defect found.
- **V02**: Verify pytest/coverage, Ruff, basedpyright, Bandit, pip-audit, Ubuntu CI, and public-repository state.
- **V03**: Generate the Korean final-report PDF and inspect every rendered page, filename, links, and personal-information exposure.
- **V04**: Run five review-work lanes and runtime debugging audit for the final SHA, then verify tags and the remote tree.

## Acceptance criteria

- The seven slide features—sign-up, products, user communication, report/block, transfer, search, and administration—work in the actual UI and server.
- Regression tests cover password handling, CSRF, authentication/authorization, sessions, file upload, XSS/SQLi, chat, transfers, report abuse, and error/log boundaries.
- Target at least 85% line coverage, zero Bandit High/Medium findings, zero known vulnerable dependencies, and zero unresolved CodeQL High/Critical findings.
- README setup reproduces the application in a clean environment and never includes default account credentials or passwords.
- The final report uses only real code, Git diff, test, and QA evidence, and includes accurate public-repository links and the submission filename.
