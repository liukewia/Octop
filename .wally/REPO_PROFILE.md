# liukewia-Octop Collaboration & Operations Profile

> Shared profile read by engineers, AI Agents, and cross-repo governance (Leader) tools. Adapt sections to fit this repository; fill in real links and identifiers without storing secrets or credentials. SOP upgrades preserve your edits.

## Issues (Task & Requirement Dispatch)
- Track cross-repo breakdowns and quality-alert follow-ups in this repository's issue tracker (`<GitHub / GitLab / internal issue tracker>`), default assignee `<default_assignee>`, label `<wally-task>`.

## Requirement Management
- Maintain day-to-day requirements in `<issue/PM platform, e.g., Jira / Linear / TAPD>` project `<project_id>` (module: `<module_name>`).

## Log Query Rules
- Logging platform: `<CLS / ELK / Loki>` (region `<region>`, logset `<logset>`, topic `<topic>`); common fields: `request_id`, `instance_id`, `trace_id`.
- Error query example: `level:ERROR AND request_id:"<id>"` (or query the last 30 minutes of `ERROR` logs via your configured log MCP tool).

## Core Monitoring & Business Metrics
- **Business Success Rate**:
  - Dashboard: `<monitoring dashboard URL>`
  - Key metric: `<metric_success_rate>` (e.g., `5m` window, SLO `>= 99.9%`, alert `<alert_name>` below `99.5%`).
- **Latency, Throughput & Errors**:
  - Latency & throughput dashboard: `<P95 / P99 latency, QPS / queue backlog dashboard URL>`
  - Error breakdown dashboard: `<Top error codes / failure distribution dashboard URL or query>`

## Release & Change Entrypoints
- Environments: prod `<prod_env>` / staging `<staging_env>` / test `<test_env>`.
- Release pipeline & change log: `<deployment pipeline or change tracker URL>` (check recent 24h changes first when triaging incidents).

## Alerts & Mitigation Runbook
- Key alerts & severity: `<P0 / P1 alert names and on-call channel>`.
- Mitigation & rollback: `<rollback pipeline, feature-flag/degradation switch, rate-limit config, or runbook link>`.

## Extended Diagnostics & Quality Dashboards (Optional)
- **Read-only Diagnostic Tools & Data Entrypoints**: MCP tools, read-only tables, or MQ queues for troubleshooting (read-only; never write directly to production data).
- **Engineering Quality Dashboards**: `<CI pipeline, unit-test / incremental coverage, or code-quality dashboard URL>`.
