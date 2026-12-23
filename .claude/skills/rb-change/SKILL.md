---
name: rb-change
description: Take a change to rb-sdr-radio from request to GitHub. Open the issue first, then commit one step at a time (interface and decision, implementation, tests), each passing on its own. Push, watch CI and update the issue. Use whenever a feature, fix or docs change in this repo is to be committed, pushed, planned "the GitHub way", or when the user names an issue number to work on.
---

# A change in rb-sdr-radio, from issue to green CI

`docs/development-process.md` is the authority. Read it before starting: it holds the issue
template, the commit table and the deploy steps. This skill is the order in which to work
and the traps found so far. If the two ever disagree, the document wins. Fix the skill.

## Before any commit

1. Settle the requirement with Stefano in the conversation. Write the issue body to a file
   in the scratchpad, never in the repo. The body has four sections, and its acceptance
   criteria must say that an output's failure never stops the others, and whether bridge
   keys change.
2. Show him the issue text, then `gh issue create --label <enhancement|bug|documentation>
   --title ... --body-file <scratchpad>/issue.md`. Creating the issue publishes it, so
   confirm first unless he has already asked for it in this conversation.
3. Note `#N`. Every commit message ends with ` #N` and the Co-Authored-By line.

## The commits

| Step | Typical files | Message |
|---|---|---|
| Architecture | `docs/RB-SDR-RADIO-IF-v1.1.md` (section and version row), `CLAUDE.md` Decisions, `docs/tech-debt.md` | `<Feature>: interface and decision #N` |
| Implementation | `rbsdrradio/`, `schema/`, `config/`, `README.md` | `<Feature>: implementation #N` |
| Tests | `tests/`, `tools/mock_bridge.py` | `<Feature>: tests #N` |

- `git add` named paths only, never `-A`: the tree often holds Stefano's own work in progress.
- Check that the implementation commit passes alone, in a worktree under the scratchpad
  (not `/tmp`):
  `git worktree add <scratchpad>/wt HEAD && (cd <scratchpad>/wt && /home/stefano/rb-sdr-radio/.venv/bin/ruff check . && /home/stefano/rb-sdr-radio/.venv/bin/pytest -q -p no:cacheprovider); git worktree remove --force <scratchpad>/wt`
- Changes to `publisher.FIELDS`, the schema or the config fail `tests/test_packaging.py`
  unless the interface document changes too. If the implementation cannot pass without
  its tests, merge the two commits and say so on the issue.
- A step with nothing to change is skipped, and the issue says so.
- New decisions go into `CLAUDE.md` Decisions in its style: the decision in bold, then the
  reason, the measurement or source, and "Stefano's call, <date>" when it was his choice.

## Push and close out

1. Run `.venv/bin/ruff check .`, `.venv/bin/pytest` and `python3 -m rbsdrradio self-test`,
   all three green.
2. `git push origin main` (direct to main is the default; use a branch and pull request only
   when review is asked for). Pushing is outward-facing, so confirm first unless already
   asked in this conversation.
3. Run `gh run list --limit 1`, then `gh run watch <id> --exit-status`.
4. Edit the issue body to tick the steps done, then comment with the commit hashes and the
   CI run URL.
5. **Do not close the issue.** The hardware check and deploy stay open. Stefano decides
   when it closes (he closed #3 himself with both unticked).

`gh issue view` fails on this repo (Projects classic deprecation). Use
`gh issue view N --json body,comments -q ...` or `gh api repos/xiaprojects/rb-sdr-radio/issues/N`.

## Scope rules that come up every time

- Protocol gaps shared by all RB radios (keep-alive, liveness) go to tech debt (TD2), never
  into one daemon.
- RB-01 UI gaps (the recordings list) are TD1, not blockers.
- Do not touch LICENSE or source headers.
- The deploy section of the process has never been exercised. Treat it as a proposal, and
  ask before bumping versions or tagging.
