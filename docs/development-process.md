# Development process

Every change goes through the same steps, in order:

**Requirement → Architecture → Implementation → Automation test → Deploy**

GitHub records each step: the requirement is an issue, and each later step is a commit
that refers to it. Issue #3 (lost dongle alert) is the worked example.

## 1. Requirement: open an issue first

Open the issue before any commit, even when the code already exists in the working tree.

```bash
gh issue create --label enhancement --title "<what the radio must do>" --body-file issue.md
```

Labels: `enhancement` for new behaviour, `bug` for a fault, `documentation` for docs only.

The body has four sections:

```markdown
## Requirement
What must happen and who needs it. No solution here.

## Acceptance criteria
- Testable statements: thresholds, timings, what must NOT happen.
- Always include: an output's failure never stops the other outputs or the daemon,
  and whether bridge keys change.

## Architecture
Which modules own what (pure policy in the controller, I/O in the daemon),
which document sections change, and what stays out of scope (tech debt such as TD2).

## Process
- [x] Requirement (this issue)
- [ ] Architecture
- [ ] Implementation
- [ ] Automation test
- [ ] Hardware check: <the concrete test on a real dongle>
- [ ] Deploy
```

Use the issue number (`#N`) in every commit that follows.

## 2–4. One commit per step, straight to main

| Step | Files | Message |
|---|---|---|
| Architecture | `docs/RB-SDR-RADIO-IF-v1.1.md` (section and version row), `CLAUDE.md` (decision), `docs/tech-debt.md` | `<Feature>: interface and decision #N` |
| Implementation | `rbsdrradio/`, `schema/`, `config/`, `README.md` | `<Feature>: implementation #N` |
| Automation test | `tests/`, `tools/mock_bridge.py` | `<Feature>: tests #N` |

Rules:

- **Each commit must pass on its own.** After the implementation commit, run the checks
  in a throwaway worktree of that commit before the tests are committed:

  ```bash
  git worktree add /tmp/wt HEAD
  (cd /tmp/wt && ../rb-sdr-radio/.venv/bin/ruff check . && ../rb-sdr-radio/.venv/bin/pytest -q -p no:cacheprovider)
  git worktree remove --force /tmp/wt
  ```

  If the implementation fails without its tests (for example `tests/test_packaging.py`
  sees the schema and interface document differ), merge the implementation and tests
  commits into one, and say so on the issue.
- Before pushing, run all three locally:

  ```bash
  .venv/bin/ruff check .
  .venv/bin/pytest
  python3 -m rbsdrradio self-test
  ```

- Commit only the files of this change. Anything unrelated gets its own issue.
- A step with nothing to change (a bug fix with no interface change, for example) is
  skipped, and the issue says so.

## After pushing

```bash
git push origin main
gh run watch <run id> --exit-status      # CI: ruff + pytest on Python 3.11
```

Then update the issue:

1. Edit the body to tick Architecture, Implementation and Automation test.
2. Comment with the commit hashes and the link to the green CI run.
3. **Leave the issue open** until the hardware check and deploy are done.

## Hardware check

Run the test written in the checklist on a real dongle, and record on the issue which
device, where, and what was observed. Update the "Not yet verified on hardware" part of
`CLAUDE.md` and the table at the end of `README.md` if they change.

## 5. Deploy

Only when it has been decided, usually after the hardware check:

1. Bump the version in `pyproject.toml` and `rbsdrradio/__init__.py`, and the OTA counter in
   `ota/rbsdrradio.version`, in one commit: `Release <version> #N`.
2. Tag `v<version>` and create a GitHub release that links the issue.
3. Build the OTA package on the Pi with `ota/create_ota_package.sh`.
4. Tick Deploy and close the issue.

## Pull requests

The default is direct commits to main. When a change is to be reviewed first, use a branch
`feature/<N>-<slug>` and a pull request whose description says `Closes #N`; the same
commits and checks apply.
