# SOP Workflow Overview and Global Rules

<!-- wally:root-summary:start -->
### Stage Dependency Quick Reference

> Read `.wally/core/` once on startup/recovery; upon entering any stage, load only its self-contained directory (`.wally/stages/0N-xxx/` non-empty rules and dedicated `skills/`) and run its checkpoint.

| Stage | Stage Directory (Default Rules + Project Standard + Dedicated Skills) | Tools / Checkpoints |
|---|---|---|
| 01 Clarify | `.wally/stages/01-clarify/` | `sop_context.py`, `create_task.py`, `date` |
| 02 Plan | `.wally/stages/02-plan/` | `.wally/docs/INDEX.md`, `date` (optional `.wally/skills/wally-open-cli/SKILL.md`) |
| 03 Implement | `.wally/stages/03-implement/` | `sop_context.py --checkpoint implement`, UT/coverage (optional `wally-open-cli`) |
| 04 Build | `.wally/stages/04-build/` | `sop_context.py --checkpoint build`, `config.json` (optional `wally-open-cli`) |
| 05 IT | `.wally/stages/05-it/` | `sop_context.py --checkpoint it`, `config.json` (optional `wally-open-cli`) |
| 06 Commit | `.wally/stages/06-commit/` | `token_report.py`, `sop_lint.py --staged`, `git`, `date` (optional `wally-open-cli`) |

- First verify the actual Clarify and Plan deliverables and required approvals before the Implement checkpoint. If only the progress entry is missing, mark the completed step in `00-overview.md`. Finish missing work first. Never tick an incomplete step. Ask only for decisions you cannot resolve.
- Run the corresponding `--checkpoint` before Implement / Build / IT when `.wally/scripts/sop_context.py` exists. Only on exit code `3`, pause and explain the gap, its impact and how to resolve it in the user's language. Keep internal logs and exit codes out of the reply. Offer the exact 12-hex token `CONFIRM SOP <12-hex>` printed by the script only as an exception option. Wait for an explicit reply. Never self-confirm, edit `.wally/local/sop-confirmations.json`, or fabricate a token such as `CONFIRM SOP 3` when no script ran or exit code was not `3`. Without a token, stop and explain the error. An exception does not count as verification.
- Build / IT auto-skip (`SKIPPED`) only when both `command` and `guide` are empty in `.wally/config.json` and `readiness != "pending"`. When the user explicitly allows skipping a configured but blocked Build / IT phase, record `[SKIPPED: user authorized; not verified]` instead of leaving it `BLOCKED` or relabeling it unconfigured. Skipped is not passed; disclose in Review.
- After each real phase transition, run only `python3 .wally/scripts/token_report.py --quiet`. Do not add `--session-marker` or `--new-session-marker`. `CURSOR_CONVERSATION_ID`, `CODEBUDDY_SESSION_ID`, `CLAUDE_SESSION_ID`, `CODEX_THREAD_ID`, and `ANTIGRAVITY_CONVERSATION_ID` are the current session. When exactly one is set, the script writes `token.json`; a later phase transition backfills usage whose log arrived late. Use `.wally/token-report-rule.md` and a marker only when that command exits 2. Omit `--quiet` at Commit.
<!-- wally:root-summary:end -->

## Progress, Time Logs, and Rework

- `00-overview.md` is the single source of truth for progress, authorization, and cross-stage decisions; every task keeps all six phases 01–06.
- Pre-generated stage files (`01-clarify.md` and other `0N-*.md` files) already exist in the task directory; read them first (`Read`) or patch with `Edit` before overwriting to avoid unread-file write errors.
- Record start/end timestamps to the second via `date "+%Y-%m-%d %H:%M:%S"`. Missing timestamps may only be backfilled from verifiable conversation evidence; otherwise redo the missing phase and record live timestamps.
- After each real phase transition, run only `python3 .wally/scripts/token_report.py --quiet`. Do not add `--session-marker` or `--new-session-marker`. A session ID in the environment counts as provided. Use `.wally/token-report-rule.md` and a marker only when that command exits 2. Omit `--quiet` at Commit.
- On leaving a phase, record its end and refresh before replacing its time row. Checking 06 with a valid end time fixes the usage cutoff. For rework, keep the original opening time, append `wally:token-reopened-at` as described in `.wally/token-report-rule.md`, uncheck 06 and refresh.
- Legitimate skips (`design.md`, unconfigured Build/IT, or a user-authorized skip of a blocked Build/IT) record the reason and a complete time row. Unconfigured and `design.md` skips use start=end, `0s`, and `0` turns; a user-authorized skip records the actual conversation turns.
- Design issues return to `02 Plan`; code/UT/Docs issues return to `03 Implement`; re-verify affected evidence after changes.
- Reference other tasks only when requested by the user; never use another task's evidence as proof for the current task.

## Interaction and Pause Boundaries

- After each phase, report the result, evidence, duration, and the next step, then wait for the user to confirm before starting the next phase. When the user explicitly allows later phases to continue, record that scope in `00-overview.md` and do not stop again inside it. Commit / Push still need their own authorization. Silence is not confirmation.
- Pause when missing business input affects implementation, on major design trade-offs or rule conflicts, on actions outside authorization (shared/prod deploy, resource deletion, external writes, Commit/Push), or at user-requested stops.
- Risk levels: Low (local/reversible) / Medium (cross-module, public API, state logic) / High (cross-component, migrations, security, concurrency, high-risk env). Low risk never waives applicable gates.

## Knowledge Base General Rules

- Start at `.wally/docs/INDEX.md`; fall back to paths declared in `.wally/project.md` and source code when missing, recording gaps.
- Preserve `origin: human` and `status: verified` pages without silent overwrite; stage-specific lookup/writeback/verification steps live in each `stages/0N-*/README.md`.
- Evidence must include exact commands, code version/scope, key outputs, and conclusions; missing tools, empty results, or all-skipped runs are not passes.
