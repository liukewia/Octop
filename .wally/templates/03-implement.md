# 03. Implement

## Project rules

Before coding, read every rule file under `.wally/stages/03-implement/` (including non-empty `standard.md`, custom `*.md`, and `rules/*.md`) and follow them in code, tests, and documentation updates. Record the paths actually read, how each constraint applied to this change, and any conflict with Core. If there are no extra project rules, record that explicitly.

## Actual changes and Plan deviations

## Red → Green → Refactor

Link each Plan case group to commands, versions, expected failure causes, key output, and passing counts. Justify omitted refactoring and non-executable-code exclusions.

## UT and incremental coverage

Record code classification, line/branch thresholds, measured incremental results, report evidence, uncovered code, and regression results.

## Defect regression (when applicable)

Actual defect assertions, before/after evidence, lowest-layer regression, and remaining environment verification.

## Docs

Affected authoritative documents, changes, and evidence for documents requiring no update.

## Incremental CR

Read project rules, including `.wally/stages/03-implement/`, and language versions; record reviewed diff, findings, fixes, rechecks, and unresolved risks.

## Completion conclusion

Passed/failed/unverified/inapplicable TDD, coverage, Docs, and CR with evidence. Failing applicable gates block Build.

## Knowledge evidence

Follow `.wally/core/workflow.md`, `.wally/stages/03-implement/README.md`, and `.wally/docs/INDEX.md` for this phase's knowledge responsibilities. Record relevant paths actually read, source checks, gaps, affected documents and updates/no-update rationale, and validation results. Final Review checks the complete task diff.

## Completion Checklist
- [ ] **Delegation node ② gate**: The end-of-stage confirmation message includes both options "Local testing / Delegate to Wally for testing (`test`)" (⚠️ applies only to the six-step workflow with Deploy / IT; the four-step workflow has no Deploy / IT — mark N/A and skip this item); self-check that both options appear before sending
- [ ] Delegation node ②: The user's choice has been recorded in `00-overview.md` Meta "Delegation decision" ② (local testing or Wally `test`) — four-step workflow N/A
