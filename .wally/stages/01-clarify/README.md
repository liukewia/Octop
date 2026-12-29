# 01 Clarify · Requirement Clarification Rules

## Core Responsibilities

- Locate the task's `01-clarify.md` (do not edit business source code in this stage).
- Read the dedicated skill in `./skills/` (default `./skills/clarify/SKILL.md`, or the user's replacement) before asking questions or writing `01-clarify.md`.
- If the user specifies a design file under `.wally/designs/` (`create_task.py --design <path>`) or `.wally/plans/design.md` exists, task creation skips this stage into `02 Plan` (delete the bound design file before committing in `06 Commit`, leaving other files in `.wally/designs/` intact).

## Quality Gates

- Define target users/scenarios, verifiable success criteria, scope & non-goals, key constraints, dependencies, and open questions; resolve business decisions before implementing.
- When user input is already sufficient, organize and verify directly without redundant interviews.
- For bug/performance tasks, capture problem criteria, input state, observed vs expected behavior, baseline evidence, and environment limits.
- Record all clarification conclusions only in `01-clarify.md`; do not create separate PRD files.

## Knowledge Base

- Check `.wally/docs/INDEX.md` (or paths in `.wally/project.md`), read relevant domain/architecture/contract pages, and record paths read, key findings, and gaps in `01-clarify.md`.

## Custom Extensions

- Put project-level requirements in `./standard.md`, extra rules in `./*.md` or `./rules/*.md`, and custom or replacement skills in `./skills/`.
