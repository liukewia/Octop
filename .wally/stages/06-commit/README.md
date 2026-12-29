# 06 Commit · Final Review & Commit Rules

## Core Responsibilities

- Run `./skills/final-review/SKILL.md` (or user replacement) for final SOP compliance and code verification, recording findings in `06-review-commit.md`.
- Complete commit prep (Token report + commit message), then run `git add`, `git commit`, and `git push` only under explicit user authorization.
- Record the actual diff, passed and failed evidence, staged scope, and authorization in `06-review-commit.md`. If the isolated verification process and temporary directory were already cleaned up when the 04/05 runner exited, write "not applicable" under external systems and resources. Do not report a second release. Test logs, screenshots, and temporary directories stay out of the repository. The commit includes this change's source, tests, docs, and this task's SOP artifacts.

## Quality Gates

1. **Time-Log Hard Gate (P0)**:
   - `00-overview.md` must have exactly six rows (01–06); completed stages need second-precision start/end, duration, and turns matching Progress and actual artifacts.
   - Missing timestamps may only be backfilled from verifiable conversation evidence; otherwise redo the missing phase and record live timestamps.
   - Legitimate skips need complete rows (`start=end`, `0s`, `0` turns) and reasons.
2. **Docs Final Verification**: verify `.wally/docs/` accuracy, code anchors, and index consistency against the full final diff (committed, staged, unstaged, untracked).
3. **Token Report & Meta Verification**: whenever `.wally/scripts/token_report.py` exists, run `python3 .wally/scripts/token_report.py` (Zero-Hook offline mode, no collector hook required) before committing, verify `00-overview.md`'s `TOKEN_USAGE` section is updated and Meta `Owner`/`Model`/`Agent` rows are auto-filled or populated (never left blank), and commit the task's `token.json` (never `token.json.tmp.*`); only record "not enabled" when the script does not exist, and never fabricate zero usage. In Cursor, after `git commit` finishes, run `python3 .wally/scripts/token_report.py --arm-post-stop-sync` (add `--auto-push` only when `git push` was authorized and executed in this turn) so the Cursor `stop` hook automatically syncs the final turn's `token.json` and `00-overview.md` after the turn ends (prefers `--amend --no-edit` + `--force-with-lease`, and rolls back to append a normal `chore(wally): sync final turn token usage` commit if force-push is rejected).
4. **Pre-Commit SOP Lint & Authorization**:
   - Delete the bound `.wally/designs/<file>.md` (only the consumed file, leaving other files in `.wally/designs/` intact) or `.wally/plans/design.md` before `git add` / `git commit` if present.
   - After `git add` and before `git commit`, run `python3 .wally/scripts/sop_lint.py --staged` (verifies stage files, non-empty templates, time log, Meta, token usage, bound design cleanup, custom stage rule mentions, and dirty staged files); fix all `[FAIL]` items before committing.
   - Default commit format: `<type>(<scope>): <subject>` (`feat/fix/perf/refactor/docs/test/chore`).
   - Stage only task-relevant files (including the task's `token.json`); never commit secrets, `token.json.tmp.*`, or temporary test artifacts; mark only "ready to commit" until Git commands actually succeed.

## Custom Extensions

- Put project-level review/commit standards in `./standard.md`, extra rules in `./*.md` or `./rules/*.md`, and custom or replacement skills in `./skills/`.
- Shared delegation skill `.wally/skills/wally-open-cli/SKILL.md` is active in stages 02–06 (trigger `wally-open-cli` on demand to inspect, approve, advance, or manage hosted tasks).
