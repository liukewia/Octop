---
name: wally-open-cli
stages: [02, 03, 04, 05, 06]
description: Delegate the current repository to open-source Wally for development or testing, then inspect or manage that task (active in SOP stages 02–06). Use for wally-open-cli, open-source delegation, status, list, approval, advance, skip, retry, and CLI configuration. Do not use it in 01 Clarify, to implement locally, to require a TAPD ticket, or to replace the separate internal skill named wally-cli.
---

# wally-open-cli

This skill is installed at `.wally/skills/wally-open-cli/SKILL.md` and automatically indexed by `.wally/scripts/sop_context.py` in SOP stages **02–06** (never in 01 Clarify). It is installed only as `wally-open-cli`. Do not write or replace `.agents/skills/wally-cli/`. Internal TAPD delegation stays with the skill named `wally-cli`.

## Current conversation sandbox

When this requirement is already running in the current Wally conversation sandbox, finish 03 Implement, 04 Build, 05 IT, and 06 Commit there. Do not install `wally-open-cli`, do not run `delegate`, and do not create another factory task with `--task-flow test` or `dev_test`. Host-component real-environment preparation, package build, and host grey upgrade, and the Yunxiao deploy pipeline, are recorded on the current task and polled to completion. Do not hot-update or open a second deployment from the chat. Enter the delegation flow below only when the user explicitly asks for a hosted handoff.

## Applicable Stages (02–06)

- **02 Plan**: delegate development and later stages after the plan is ready (`wally-open-cli delegate --task-flow dev_test`), or inspect/manage hosted tasks.
- **03 Implement**: delegate testing once local coding and unit tests finish (`wally-open-cli delegate --task-flow test`), or track hosted tasks.
- **04 Build / 05 IT / 06 Commit**: delegate testing (`test`) or run `status`, `list`, `approve`, `advance`, `skip`, `retry`, and `config show`.

The open-source command is `wally-open-cli`, from the package `@tencent/wally-open-cli`. Do not install, upgrade, or invoke `@tencent/wally-cli`; that package is the internal client. The open-source flow creates a hosted task from a repository, component, and development branch. Requirements live in the SOP files on that branch. Wally does not read TAPD or any other ticket.

Do not ask for a TAPD URL and do not pass `--tapd-url`. Attach that flag only when the user already supplied a full ticket URL and asked to store it.

The hosted task name is the first line of `00-overview.md`. Before delegating, replace the template heading with the real requirement, for example `# [2026-11-03] Restore the import flag`. The service removes the date and the `#`, brackets, and quotes around that text, leaving `Restore the import flag`. A heading that still contains `<Task title>` or `YYYY-MM-DD` falls back to the development branch name.

## Readiness

Run `wally-open-cli --help` first. If the command is missing, install the open package: `npm install -g @tencent/wally-open-cli@latest --registry=https://mirrors.tencent.com/npm/`. Do not install `@tencent/wally-cli`; that package targets the internal deployment and treats a ticket URL as required.
Install `httpx` and `pydantic` with the user's Python only after `ModuleNotFoundError`. Do not install those names with npm.
Run `wally-open-cli config show` to check `config.api_base_url`. The default is `http://wally.woa.com`. To delegate to another environment, edit `api_base_url` in `~/.wally/config.json` or set `WALLY_API_BASE_URL` for the command. Check `/ok` on the effective address before delegating.

## Delegate

```bash
wally-open-cli delegate \
  --task-flow dev_test \
  --repo "<actual-repository>" \
  --component-name "<actual-component>" \
  --base-branch "<actual-baseline>" \
  --new-branch "feature/<actual-task>" \
  --env-id None
```

Required inputs:

- `--task-flow`: `dev_test` after the plan hands off development and later stages; `test` when local implementation is done and only testing remains.
- `--repo`: the repository the user named. Do not read config, use a default, or invent one.
- `--component-name`: the matching component. Ask when missing. Comma-separate joint components.
- `--base-branch`: the actual baseline. Different components use `component:branch` mappings.
- `--new-branch`: the current local branch from `git branch --show-current`, starting with `feature/` or `hotfix/`. It must differ from every baseline. Do not use `main`, `master`, or `release/*`.
- `--env-id`: required by the CLI. Use the user's environment id, or `None` when they have none. Do not ask for a ticket to fill it.

If `--staffname` is omitted, the CLI reads the Wally RTX from the `负责人` (owner) field in the local `00-overview.md` Meta table. Pass `--staffname` explicitly if the task file does not identify an owner.

`--tapd-url` is optional and omitted by default. A supplied value must be a full TAPD URL; a numeric id is rejected. Optional flags: `--pattern` (`code` by default, `ask` for Q&A), `--no-auto-commit`, `--it-plugins`, `--owner`, `--project-id`, `--assistant-id`, `--agent-name`. Use `--force-new` only when the user explicitly wants the previous task closed and a new one created.

For `dev_test`, `00-overview.md`, `01-clarify.md`, and `02-plan.md` must already be committed and pushed in the new branch's diff against the baseline. `test` does not require them. Do not use removed flags `--context-dir`, `--context-file`, or `--push-sop`.
Confirm the baseline and new branch with the user before running the command.

## Other actions

- `wally-open-cli status <task_id>` reads the returned task id.
- `wally-open-cli config show` shows the effective service address.
After delegation returns a task ID, report the ID and dashboard link. Follow progress with `status`. Report blockers without requesting or performing approvals in the handoff chat.

- Use `list`, `approve`, `advance`, `skip`, and `retry` only for the requested state change. Verify unfamiliar flags with the installed `--help`. Progress checks use `status`, not advance/skip/retry.

On success, report `task_id` and `wally_task_url`, and say that `wally-open-cli status <task_id>` can follow progress. On failure, quote `error`, keep the evidence, and do not claim the task was created or retry it automatically.
