# 06. Commit

## Final Review

Final diff, changed evidence recheck, findings/fixes, Plan deviations, defect closure, and unresolved risks.

## Time-log audit

Check each phase's start/end, duration, rounds, and artifacts. Recover times only from real conversation evidence. Blank/missed/unsupported retrospective records fail: return to and redo the missing phase, record actual times, and do not enter Commit.

## External systems and resources

Actual authorized handling/results, or evidence of inapplicability. Never report unexecuted actions as successful. If the isolated verification environment was already cleaned up when the 04/05 runner exited, record that as not applicable. Test logs, screenshots, and temporary directories stay out of the repository.

## Commit preparation

- Temporary design handoff cleanup: if this task is bound to a `.wally/designs/<file>.md` or `.wally/plans/design.md` (or a task-local `design.md`) exists, delete only that consumed design file BEFORE `git add` / `git commit` (leaving other files in `.wally/designs/` intact) so it is not committed.
- Message and explicitly staged files:
- Token report: before committing, roll up this task's `token.json` into `00-overview.md` (run `python3 .wally/scripts/token_report.py`, verify the `<!-- TOKEN_USAGE_START -->` section is updated, and commit `token.json` with the task without `token.json.tmp.*`). Check usage by phase and model. Report turns and observed requests separately. Explain disabled or partial collection. Verify that the shared ledger uses indented JSON without request IDs. Keep the index and audit files under `.wally/local/` out of Git.
- Overview updates and applicable gate conclusions:
- Commit/Push authorization and stop boundaries:

## Execution results

Actual Commit/Push results and failure reasons. Preparation alone is recorded as not executed, not submitted.

## Knowledge evidence

Follow `.wally/core/workflow.md`, `.wally/stages/06-commit/README.md`, and `.wally/docs/INDEX.md` for this phase's knowledge responsibilities. Record relevant paths actually read, source checks, gaps, affected documents and updates/no-update rationale, and validation results. Final Review checks the complete task diff.
