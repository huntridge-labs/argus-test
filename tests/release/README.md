# Release check

Every day, this installs the newest Argus from PyPI and uses it like a new user.

## Run it

You need Python 3.11 or newer, and Docker running. From the top folder of this repo:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U argus-security pytest
pytest tests/release
```

No Docker running? Add `-m "not docker"`. The `docker` command must still be installed.

## When it goes red

| You see | Do this |
|---|---|
| `XPASS(strict)` | Good news. A release fixed a known bug. Delete the `known_bug` mark on that test. |
| A download or network error | Run it again. |
| Any other failure | The release likely broke something. The output shows the command and what Argus said. |

If the bug is real, open an issue in [argus](https://github.com/huntridge-labs/argus/issues). Then put `@known_bug(<issue number>)` above the test, so the check stays green until it is fixed.

## Add a test

In `test_new_user.py`, write what a user would type, then check what they would see:

```python
def test_version(project):
    assert argus("--version").returncode == 0
```

`project` is a small app with one planted bug. Add `@docker` if the test runs a real scanner container.
