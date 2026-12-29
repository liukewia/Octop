Update this single line in the task's `05-it.md` as cases run. Add it if missing. Check it and replace the placeholder. Preserve confirmed findings before a runner overwrites the report and restore the line after a rerun.

- [ ] Regressions caught by historical cases: <count | N/A | UNKNOWN> <!-- historical_regressions -->

Count each distinct product defect introduced by this change once, only when a pre-existing case exposed it and passed after the fix. Note the case ID and fix evidence below. Exclude pre-existing failures, flaky tests, environment and test issues. Multiple cases or retries for the same defect count once.

Use 0 for no confirmed catches after completed evaluation, N/A if no historical cases ran, and UNKNOWN for unresolved attribution. Update after verification. This is a record only, with no extra runs or gates.
