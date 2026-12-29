<!-- wally:sop_token_report:start -->
## Current conversation token snapshot

Project maintainers ship the repository scripts and SOP rules through `wally-init`. Developers use those files directly after opening the project. Setup does not install a user-level hook or create a project client directory. Running `python3 .wally/scripts/token_report.py` in Cursor idempotently registers the machine's Cursor user hook for `beforeSubmitPrompt`, `afterAgentResponse`, and `stop`, and keeps existing hook commands.

Each refresh scans only the active session. The report retains usage from all previously observed sessions for the same task branch and opening time, deduplicated by client, session and request ID. Codex also distinguishes threads and agents. Empty scans preserve history. For a given Cursor session, a nonempty result from a new usage source replaces the previous source to avoid double counting.

1. After updating the overview for a phase transition, run only `python3 .wally/scripts/token_report.py --quiet`. Do not add `--session-marker` or `--new-session-marker`. Omit `--quiet` for Commit preparation. `CURSOR_CONVERSATION_ID`, `CODEBUDDY_SESSION_ID`, `CLAUDE_SESSION_ID`, `CODEX_THREAD_ID`, and `ANTIGRAVITY_CONVERSATION_ID` are the current session. When exactly one is set, the script writes `token.json` in the task directory. Later refreshes backfill late logs within the task windows. Do not record missing usage as zero.
2. Use a marker only when that command exits 2 because the session is unknown or ambiguous. First run `python3 .wally/scripts/token_report.py --new-session-marker`, then in the next tool call pass the printed marker to `python3 .wally/scripts/token_report.py --quiet --session-marker <marker>`. Do not take this path when the environment already has one session ID.
3. At task creation, pass a fresh marker from the opening turn to `create_task.py --session-marker <marker>` to recover that turn's timestamp. If the log lacks a timestamp, supply a known time with `--opened-at <timezone-aware ISO timestamp>`. Codex can still detect its active turn.
4. CodeBuddy, Claude Code and Antigravity read workspace-owned local logs. Cursor's session ID is `CURSOR_CONVERSATION_ID`, and per-turn usage comes from `~/.wally/wally-init/cursor_usage.jsonl`. It does not depend on a marker appearing in the chat log. When a team already provides a Cursor Admin API JSON export with a `usageEvents` array, point `WALLY_CURSOR_USAGE_EXPORT` at its readable file. The report reads only the current session and task time window without admin credentials. A submitted Cursor turn whose end hook never wrote usage stays in the ledger as unobserved: do not record it as zero and do not estimate tokens. When usage later lands, the same `generation_id` is replaced with the real totals. After writing usage, the Cursor hook tries to refresh the current task ledger. The hook process does not receive `CURSOR_CONVERSATION_ID`, so the refresh passes the payload `conversation_id` as `--client cursor --session-id`. If that refresh fails, the next phase transition or explicit report still rescans the whole window. After `git commit` in 06 Commit, running `python3 .wally/scripts/token_report.py --arm-post-stop-sync` (plus `--auto-push` when `git push` was authorized and executed) writes a one-shot `.wally/local/pending_token_sync.json` marker; when the turn ends, the `stop` hook refreshes the ledger and automatically amends only `token.json` and `00-overview.md` (plus `git push --force-with-lease` when `auto_push` is set), rolling back to append a normal `chore(wally): sync final turn token usage` commit + `git push` if force-push is rejected. Without an independent usage source it reports unobserved. A later phase transition backfills late logs. Do not record missing usage as zero. Chat logs without token counts are not a reason to switch to `--session-marker`.

For Cursor CLI, save the JSONL output of `cursor-agent -p --output-format stream-json ...` outside the repository and point `WALLY_CURSOR_CLI_LOG` at that file. It takes precedence over a team export. The report checks the workspace, session, task window and native request ID.

The default Antigravity sandbox may expose the current transcript while denying reads of the workspace index. In that case, refresh from a regular terminal in the project root with the same recorded marker and keep the sandbox settings.

### Closing and reopening a task

1. **On leaving a phase**, enter its end time in `00-overview.md` and refresh as described above before replacing any of the six time rows. This preserves the earlier interval if you repeat a phase.
2. **To close the task**, check 06 in Progress, enter a valid end time for 06 and run `python3 .wally/scripts/token_report.py`. Both entries are required to fix the cutoff. A timestamp specified to the second includes that entire second. More precise timestamps keep their exact cutoff. Refreshes use the original request start time for late logs. A Cursor generation submitted during the window can receive usage from a later `stop`. New requests after the cutoff are excluded.
3. **For rework after closure**, keep the original `wally:token-opened-at` and all earlier reopening markers. Append `<!-- wally:token-reopened-at: 2026-01-15T09:20:00+08:00 -->` on its own line before the token snapshot in the overview. Replace the example with the actual reopening time after the last cutoff, including the time zone. Uncheck 06, record the new phase times and refresh as usual. To close again, update the end time for 06, check 06 and refresh. The gap stays excluded. Unchecking 06 alone does not reopen a closed task.

### Ledger and accounting

All five clients use `requests` in `token.json` (`version: 3`) for task totals. Each row groups requests by client, session, turn, SOP phase (`phase`) and model. It keeps the earliest timestamp and usage totals. The overview combines rows from the same turn.

- Codex uses the thread, agent and native `root_turn_id` to identify turns. It reports main threads, subagents and guardian approval agents separately.
- CodeBuddy, Claude Code and Antigravity distinguish user turns by `turn_id`, preferring native identifiers. Different turns can have identical text.
- Cursor hooks deduplicate by `generation_id`. The CLI and team export count observed requests or usage events. Never infer internal calls from a generation.
- A merged row records the number of calls in `request_count` without persisting verbose `covered_request_ids` arrays. A single observed request counts as one by default. Unobserved turns add no calls. Usage is already summed, so do not multiply it by the call count.

The shared ledger uses two-space JSON indentation. Request IDs, ID lists and request-derived turn keys stay in `.wally/local/token-index/<index_sha256>.json` (directory 0700, file 0600, ignored by Git). Never commit local files. The digest in `collection.index_sha256` binds the private identities to the public rows and collection. A partial rescan can add verified new IDs. On another machine, complete original logs can reconstruct the index only if its digest matches. On missing evidence or permission errors, keep the previous snapshot and check the warning. Only the terminal warning shows local log paths. Restore the corresponding local file or the original logs before retrying.

Supports ancestor workspaces up to 3 levels (excluding `$HOME` and `/`), `cwd -> script .wally root -> *_PROJECT_DIR` repo resolution, default-branch (`main`/`master`) first-prompt retention for locked sessions, CodeBuddy CLI full-step and nested usage schemas, and effective usage vs. cache-read breakdowns. End times specified to the second include the full second. The next phase takes precedence at shared boundaries. A zero-duration phase fills only an otherwise uncovered second. A Claude tool result with an image and no user text continues the turn. A user sending an image alone starts a new turn.

`collection.task_windows` and `collection.phase_windows` store each interval as a single JSON string on its own line. A `/` separates the ISO 8601 timestamps, each with milliseconds and an explicit UTC offset. An open interval uses `..` in place of the end time. Each phase interval starts with a two-digit phase number and a space.

```json
{
  "task_windows": [
    "2026-12-28T12:23:46.000+08:00/2026-12-28T12:40:17.999+08:00"
  ],
  "phase_windows": [
    "03 2026-12-28T12:23:46.000+08:00/2026-12-28T12:40:17.999+08:00"
  ]
}
```

The script still reads legacy arrays of millisecond values. It verifies any existing index against the original ledger before migration. A successful refresh writes the new format and removes `window_label`. Preview and replay leave the ledger unchanged. Usage without phase evidence remains `unassigned` and counts toward the task total.

### Recover previous phase visits from Git

To recover overwritten visits, first run `python3 .wally/scripts/token_report.py --recover-phases preview`. Review the added intervals and the change in calls and tokens for each phase, including unassigned usage. Preview leaves the overview, ledger and audit files untouched. After reviewing, run `python3 .wally/scripts/token_report.py --recover-phases apply` to rescan and save the intervals. Normal refreshes reuse them. New logs or commits between commands can change the result.

Recovery reads only the local task branch and its branch reflog. The path, branch and opening time must match. Only completed standard visits inside a task interval qualify. Current and saved visits take priority. For a phase with the same start, the newest matching historical revision wins. Recovery never changes the task cutoff from Git. Shallow history, expired reflogs, uncommitted visits or missing request logs can limit recovery.

### Verify audit records

For managed tasks, previously stored out-of-window records, including legacy `collection.excluded` entries, move to `.wally/local/token-audit/<sha256>.json`. Each `collection.excluded_archives` batch stores only `request_count`, `total_tokens` and the SHA-256 digest of the file bytes. Exclude these counts from usage. Keep audit files local and check their digest before inspecting them. Other machines retain the totals but cannot reconstruct details from the digest. If archival fails, check storage permissions and retry with the original ledger. Nonstandard paths also keep details local.
 If missing IDs or logs prevent an accurate split, the original aggregate stays intact. The report flags it as `boundary_unverified`. New aggregates also record the last request start time in `last_started_at` to check interval boundaries. Usage without task scope is replay-only until the original branch and opening time are verified. Never infer overwritten history from the current six rows. Use `--no-refresh` to replay saved records without changing the ledger.

All clients and the Cursor hook check the full prompt before limiting summaries to 120 characters. Ordinary questions about credentials and clear usage counts such as “Total Token: 1000” can remain. Credential assignments (including camelCase password fields such as `dbPassword`), authentication headers, URLs containing credentials, likely tokens and ambiguous short numeric assignments hide the entire prompt. `token.json` omits local `transcript_path` values. Matching summaries alone do not identify a turn.

A refresh accepts legacy `requests`, legacy rows with `covered_request_ids`, and Codex `turns` without counting usage twice. When a full scan verifies the original native turn, agent and call evidence, that turn is recomputed and re-sliced by phase and model. Incomplete or missing logs preserve existing totals to avoid double counting or data loss.
<!-- wally:sop_token_report:end -->
