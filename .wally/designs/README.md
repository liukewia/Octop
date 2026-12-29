# Requirement Designs Directory (`.wally/designs/`)

This directory holds multiple requirement design files awaiting development (for example `<name>.md` or `<slug>/design.md`), using the same workflow as `.wally/plans/design.md`.

## Usage

1. **Store requirements**: Place one or more requirement design files in this directory; `wally-init` upgrades preserve all user design files here.
2. **Develop a single requirement**: When the user specifies a requirement file, bind it with `--design` when creating the task:
   ```bash
   python3 .wally/scripts/create_task.py YYYY-MM-DD_title --branch <branch> --design .wally/designs/<file>.md
   ```
   Shorthand relative to `.wally/designs/` (such as `--design <file>.md`) is also accepted. Task creation automatically skips `01 Clarify` into `02 Plan`, and `sop_context.py` loads the bound design file in `02 Plan`.
3. **Develop multiple requirements in parallel**: When the user specifies multiple design files, dispatch them via multiple agents (or multiple sandboxes on the Wally platform), each binding its own single design file on its own branch.
4. **Cleanup before commit**: Before `git add` / `git commit` in `06 Commit`, delete **only the bound design file** completed by this task and leave other design files in `.wally/designs/` intact.
5. **Backward compatibility**: The legacy single-file `.wally/plans/design.md` flow remains supported.
