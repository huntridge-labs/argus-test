# Argus test suite

[![Argus Test Suite](https://github.com/huntridge-labs/argus-test/actions/workflows/test-suite.yml/badge.svg)](https://github.com/huntridge-labs/argus-test/actions/workflows/test-suite.yml)
[![Release check](https://github.com/huntridge-labs/argus-test/actions/workflows/release-check.yml/badge.svg)](https://github.com/huntridge-labs/argus-test/actions/workflows/release-check.yml)

This repo uses [Argus](https://github.com/huntridge-labs/argus) the way an outside user does, every day. It finds the breaks Argus can't see from inside its own repo. When a check fails, it opens an issue here. The issue closes when the check passes again.

## What it checks

| Check | What it does |
|---|---|
| [Release check](tests/release/README.md) | Installs the newest Argus from PyPI, follows the Argus README, and checks what a new user would see. |
| [Hardening workflow](.github/workflows/test-suite.yml) | Runs start to finish. Trivy and Checkov both find a planted open door. |
| [Container workflow](.github/workflows/test-suite.yml) | Builds and scans two images, finds old packages, and reports the right numbers. |
| [Bandit and Gitleaks actions](.github/workflows/test-suite.yml) | Each finds a planted problem and blocks the job. |
| [OpenGrep action](.github/workflows/test-suite.yml) | Finds a planted bug. |

Argus tests its own code, scanners and settings. Don't repeat those here. A new check belongs in this repo only if Argus could pass its own tests and still be broken for users.

## When a check goes red

1. Open the failed job. The failed step says what Argus should have done.
2. If it was a download or network error, run it again.
3. If Argus broke, open an issue in [argus](https://github.com/huntridge-labs/argus/issues) and link the run.

The release check has [its own guide](tests/release/README.md#when-it-goes-red).

## Run it

- **Test suite:** it needs GitHub. Open [the workflow](https://github.com/huntridge-labs/argus-test/actions/workflows/test-suite.yml) and click "Run workflow".
- **Release check:** it also runs on your own machine. [Here's how](tests/release/README.md#run-it).

GitHub stops daily runs after 60 days with no activity in the repo. If the last run is old, turn the workflow back on from its page.

## Add a check

Put the planted problem in `tests/outside`, then add a job to [test-suite.yml](.github/workflows/test-suite.yml). `tests/outside/found.sh` checks that Argus reported the file you planted.
