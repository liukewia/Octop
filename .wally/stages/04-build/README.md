# 04 Build · Build & Verification Environment Deploy Rules

## Pre-Check

- Build artifacts and deploy to the verification environment for `05 IT` (not production release).
- Read `execution.json` → `build`:
  - If `readiness == "pending"`: mark `BLOCKED` and ask the user to supply `gaps`; never auto-skip.
  - If both `command` and `guide` are empty: auto-`SKIPPED` (keep task-creation zero-duration row); skipped is not passed and must be disclosed in Review.
  - Otherwise: run `python3 .wally/scripts/sop_context.py --checkpoint build` and execute the configured method. Missing tools, environment, permissions, or failures stay `BLOCKED` until the user explicitly allows a skip; do not relabel that as unconfigured.
  - After an explicit user skip (for example "skip these two steps"), rewrite `BLOCKED` to `[SKIPPED: user authorized; not verified]`, check Progress, and record the authorization plus unverified scope. That is not a pass. Without that authorization, keep `BLOCKED`.

## Quality Gates

- Record deploy scope, code version, effective verification evidence, and executable rollback.
- For configured bug/performance tasks, capture pre-fix baseline A before updating (or document comparable historical evidence and rationale).
- **Isolated verification and cleanup**: follow this task's `execution.json` `build.command`, `guide`, `verify`, and `rollback`. The isolated instance uses a temporary directory and a loopback port, and does not touch the resident service or the real database. When the runner exits, stop the instance and remove its data directory. Record the code version, command, exit code, effective check, and cleanup result in `04-build.md`. Cleanup happens in this stage.
- **Host component (`compute` / `bm_compute`) deployment constraint**: host components do not support hot-updates. 04 Build stays on the current task and runs three platform steps: prepare a real environment that already has a host, build the target branch, then grey-upgrade that host and poll until it finishes. Stay in the current conversation sandbox. Never run `wally-open-cli delegate` to create another factory task, never run `vortex/install_public.sh`, and never ask for `TAPD/Zhiyan/QTA/Knot` shell tokens when TAPD MCP is already configured.
- **Yunxiao deployment constraint**: 04 Build reuses or prepares a verification environment, then the platform starts the Yunxiao deploy pipeline directly and polls it to a terminal state. A trigger without a finished run, or a compile/deploy failure, is not `DONE`. Stay on the current task and do not create another factory task.

## Knowledge Base

- Read deployment guides bound in `.wally/project.md` and write back any new environment/deployment facts.

## Custom Extensions

- Put optional stage config in `./config.json` (takes precedence over root `.wally/config.json`); when `config.json` is not configured, fallback automatically reads non-empty `./standard.md`. Put extra rules in `./*.md` or `./rules/*.md`, and optional stage skills in `./skills/`.
- Shared delegation skill `.wally/skills/wally-open-cli/SKILL.md` is active in stages 02–06 (trigger `wally-open-cli` on demand for testing delegation or hosted task management).
