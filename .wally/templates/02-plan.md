# 02. Plan

## Design and change scope

Link requirement criteria, files/modules, dependencies, risk classification, and rationale.

## Call chains and compatibility

Record affected state machines, fallback/retry, terminal exits, side-effect timing, protocol/data changes, and rollback.

## UT design

Case IDs, initial states, assertions, and test locations; cover positive/negative/boundary/error cases and applicable Unicode inputs. Design lowest-layer Red/Green for bugs/performance.

## IT design (six-step workflow)

Case IDs, environment, prerequisite data, assertions, commands, and result criteria. Load relevant project extensions; design executable entrypoints for unsupported runner scenarios.
A/B: baseline version/evidence, equivalent conditions, post-fix verification, and multi-run performance statistics.

## Risks and completion conclusion

Decisions, uncovered boundaries, authorization needs, and fallback. Applicable tests are designed before implementation.

## Knowledge evidence

Follow `.wally/core/workflow.md`, `.wally/stages/02-plan/README.md`, and `.wally/docs/INDEX.md` for this phase's knowledge responsibilities. Record relevant paths actually read, source checks, gaps, affected documents and updates/no-update rationale, and validation results. Final Review checks the complete task diff.

## Completion Checklist

- [ ] **Delegation node ① gate**: The end-of-stage confirmation message includes both options "Continue locally / Delegate to Wally (`dev_test`)"; **never** ask only "whether to proceed to Implement + UT + Docs"; self-check that both options appear before sending
- [ ] Delegation node ①: The user's choice has been recorded in `00-overview.md` Meta "Delegation decision" ① (local development or Wally `dev_test`)
