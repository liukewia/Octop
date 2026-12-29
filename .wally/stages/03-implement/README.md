# 03 Implement · Coding & Self-Test Rules

## Pre-Check

- Run `python3 .wally/scripts/sop_context.py --checkpoint implement` before editing business code.
- Follow non-empty `./standard.md`, custom `./*.md`, and `./rules/*.md` rules; when rules conflict, the stricter rule applies.

## Quality Gates

1. **Red → Green → Refactor**: write failing tests first (expected assertion failure, not syntax/env failure), implement to pass with the same assertions, keep passing after refactoring. Do not fabricate Red/Green for docs-only changes.
2. **Incremental Coverage**: verify incremental line/branch coverage on added/modified production code against `.wally/project.md` thresholds; mark `N/A` if no executable branches; never fabricate or substitute total repo coverage.
3. **Docs Writeback**: write verified conclusions into the affected authoritative topic docs under `.wally/docs/` (e.g., `apis/`, `integrations/`, `unittest/`, `overview/`) or `.wally/project.md` with updated code anchors; keep `.wally/docs/INDEX.md` as a directory of links only and never dump detailed API steps, test conventions, or business logic directly into `INDEX.md`. Record source→doc mapping and verification in `03-implement.md`.
4. **Incremental CR**: run `./skills/incremental-review/SKILL.md` (or user replacement) on the current diff; resolve all P0/P1 findings before entering `04 Build`.
5. **Evidence**: record exact commands, exit codes, key outputs, and conclusions in `03-implement.md`.
6. **Test Scope & Temp Directory**:
   - By default, run only affected tests and related regressions. Use the project's configured test runner and select directories, files, or cases based on the change. For `pytest`, pass the relevant paths or node IDs explicitly.
   - Run the full suite once after implementation, targeted checks, and documentation updates are complete if project rules or CI require it, or if the regression scope cannot be determined reliably. Record the test scope and the decision on the full suite with its rationale in `03-implement.md`. If a failure requires another iteration, rerun affected tests first.
   - Write temporary test logs, JUnit XML, and coverage artifacts **inside the workspace** (e.g. `.wally/tmp/` or repo `logs/`) rather than `/tmp` to avoid out-of-workspace approval stalls.
   - When unrelated subdirectories have known baseline failures, record them and avoid repeatedly switching `HEAD` via `/tmp` backups to compare against the baseline.

## Custom Extensions

- Put project-level coding/test standards in `./standard.md`, extra rules in `./*.md` or `./rules/*.md`, and custom or replacement skills in `./skills/`.
- Shared delegation skill `.wally/skills/wally-open-cli/SKILL.md` is active in stages 02–06 (once local implementation and unit tests finish, you can trigger `delegate --task-flow test` or inspect/manage hosted tasks).
