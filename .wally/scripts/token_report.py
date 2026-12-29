#!/usr/bin/env python3
"""Refresh the current conversation's task usage from local client logs."""
from __future__ import annotations

import argparse
from datetime import datetime, timedelta, timezone
import errno
import hashlib
from html import escape
import json
import os
from pathlib import Path
import re
import sqlite3
import subprocess
import sys
import time
from typing import Any
from urllib.parse import unquote

sys.dont_write_bytecode = True

START = "<!-- TOKEN_USAGE_START -->"
END = "<!-- TOKEN_USAGE_END -->"
TOKEN_FILE_NAME = "token.json"

# Kept inline (not imported from _token_common) because this script is copied
# standalone into .codebuddy/scripts/ and .codex/scripts/ without a hooks-dir import.
CLIENT_CODEBUDDY = "codebuddy"
CLIENT_CURSOR = "cursor"
CLIENT_CODEX = "codex"
CLIENT_CLAUDE = "claude"
CLIENT_ANTIGRAVITY = "antigravity"
CODEBUDDY_SOURCES = ("ide_index", "cli_jsonl")
# Exclude interrogatives from the Chinese verbs for "is" and "as".
_ASSIGNMENT_VERB = (
    r"(?:\u662f(?!\u5426|\u4e0d\u662f|\u4ec0\u4e48)"
    r"|(?:\u662f\u5426\s*)?\u4e3a(?!\u4ec0\u4e48))"
)
# Password fields can end in a camelCase suffix. Match at the suffix, then
# require a value so discussing the field name alone stays readable.
_PASSWORD_FIELD = r"(?:pwd|passw(?:or)?d|passphrase)"
# Match values before shortening the prompt. The generated hook uses the same pattern.
SENSITIVE_PROMPT = re.compile(
    r"(?ix)"
    # Consume only bounded predicates, pwd output and explicit counts.
    # Keep scanning the suffix for assignments and credentials.
    rf"(?P<usage>(?:\u5bc6\u7801|\u51ed\u636e|\btoken|{_PASSWORD_FIELD}|\bapi[_-]?key|\bsecret)"
    r"\s*(?:\u662f\u5426\s*)?\u4e3a\s*(?:\u7a7a|\u771f|\u5047|None|null|true|false)"
    r"(?:\u5219\u8df3\u8fc7)?(?=$|[\s,.?!;\uff0c\u3002\uff1f\uff01\uff1b])"
    r"|(?:\A|(?<=\s))pwd[ \t]*(?::|\u662f)[ \t]+/(?:[\w.-]+/)*[\w.-]*(?=$|\s)"
    r"|\Atoken[ \t]*\uff1a[ \t]*[0-9]{1,4}\u3002?\Z"
    r"|(?:\u540c\u6b65|\u7edf\u8ba1|\u6d88\u8017|\u8f93\u5165|\u8f93\u51fa|\u5408\u8ba1|\u7d2f\u8ba1"
    r"|\u603b\u8ba1|\b(?:input|output|total|consumed))"
    r"[ \t]*token[ \t]*[:\uff1a][ \t]*(?:[0-9]{1,9}|[0-9]{1,3}(?:,[0-9]{3}){1,2})"
    r"(?=\Z|\s|[;\u3002\uff0c\uff1b]|,(?!\d)))"
    # Chinese password/passcode/verification code followed by a value without punctuation.
    r"|(?:\u5bc6\u7801|\u53e3\u4ee4|\u9a8c\u8bc1\u7801)(?:\d+|\s+[!-~])"
    r"|(?:\u5bc6\u7801|\u53e3\u4ee4|\u5bc6\u94a5|\u51ed\u636e|\u4ee4\u724c|\u9a8c\u8bc1\u7801"
    rf"|{_PASSWORD_FIELD}|(?<![a-z0-9])(?:secret|credentials?|authorization|bearer"
    r"|(?:api|private|secret(?:[_\s-]?access)?)[_\s-]?key|secret[_-]?id|cookie|sessionid"
    r"|(?:access|auth|refresh)[_\s-]?token))"
    rf"""(?:\\*["'\x60])?\s*(?:[:=\uff1a]|{_ASSIGNMENT_VERB}|(?:\u8bbe\u7f6e|\u4fee?\u6539)\u4e3a)\s*\S"""
    r"|(?:\u5bc6\u94a5|\u51ed\u636e|\u4ee4\u724c)\s+(?:[a-z_./+=-]|\d{4,})"
    rf"""|(?<![a-z0-9])token(?:\\*["'\x60])?\s*(?:(?:=|{_ASSIGNMENT_VERB})\s*\S|[:\uff1a]\s*[!-~])"""
    rf"|(?:{_PASSWORD_FIELD}|\b(?:secret|credential|api[_\s-]?key|(?:access|refresh)[_\s-]?token))"
    r"\s+(?:is\s+\S|[a-z0-9._~+/-]*[0-9_/+=-])"
    r"|\bbearer\s+(?:token\s+[!-~]|(?!token(?:\s|$))[a-z0-9._~+/-]+)"
    r"|\bbasic\s+(?!authentication\b)[a-z0-9+/]{8,}={0,2}"
    r"|-----BEGIN\s+(?:[A-Z0-9]+\s+)*PRIVATE\s+KEY-----"
    rf"|--(?:token|[a-z0-9_]*{_PASSWORD_FIELD}|secret|api-key)\s+\S"
    r"|\bssh\s+\S+@\S+|\b[a-z][a-z0-9+.-]*://[^/\s]+@"
    r"|[?&](?:token|key|signature|code|password|secret|scode)=[^\s&]+"
    r"|\b(?:sk-|gh[pousr]_|glpat-)[a-z0-9_-]{12,}"
)


def as_int(value: Any) -> int:
    try:
        return int(value or 0)
    except (TypeError, ValueError, OverflowError):
        return 0


def as_float(value: Any) -> float:
    try:
        return float(value or 0)
    except (TypeError, ValueError):
        return 0.0


_PERMISSION_DENIED_PATHS: list[str] = []
_ACTIVE_TARGET_SESSION: str = ""


def _reset_permission_denied() -> None:
    _PERMISSION_DENIED_PATHS.clear()


def _record_permission_denied(path: Path, exc: OSError) -> None:
    if isinstance(exc, PermissionError) or getattr(exc, "errno", None) in (errno.EPERM, errno.EACCES):
        text = str(path)
        if text not in _PERMISSION_DENIED_PATHS:
            _PERMISSION_DENIED_PATHS.append(text)


def _safe_is_dir(path: Path) -> bool:
    try:
        return path.is_dir()
    except OSError as exc:
        _record_permission_denied(path, exc)
        return False


def _safe_is_file(path: Path) -> bool:
    try:
        return path.is_file()
    except OSError as exc:
        _record_permission_denied(path, exc)
        return False


def _safe_glob(path: Path, pattern: str) -> list[Path]:
    try:
        return list(path.glob(pattern))
    except OSError as exc:
        _record_permission_denied(path, exc)
        return []


def token_work_disabled(branch: str) -> bool:
    name = (branch or "").strip()
    if name in ("master", "main"):
        return True
    return name == "release" or name.startswith("release/")


def _is_default_branch(branch: str) -> bool:
    return (branch or "").strip().lower() in ("main", "master", "head")


def git_branch(repo: Path) -> str:
    try:
        return (
            subprocess.check_output(
                ["git", "branch", "--show-current"],
                cwd=str(repo),
                stderr=subprocess.DEVNULL,
                timeout=3,
            )
            .decode("utf-8", errors="replace")
            .strip()
        )
    except Exception:
        return ""


def _resolve_repo_root(explicit_repo: str | None) -> Path | None:
    if explicit_repo:
        return find_repo(Path(explicit_repo))
    candidates: list[Path] = [Path(os.getcwd())]
    here = Path(__file__).resolve()
    if here.parent.name == "scripts" and here.parent.parent.name == ".wally":
        candidates.append(here.parent.parent.parent)
    for key in ("CODEBUDDY_PROJECT_DIR", "CLAUDE_PROJECT_DIR", "CURSOR_PROJECT_DIR"):
        raw = os.environ.get(key, "").strip()
        if raw:
            candidates.append(Path(raw))
    for candidate in candidates:
        repo = find_repo(candidate)
        if repo is not None:
            return repo
    return None


def find_repo(start: Path) -> Path | None:
    cur = start.resolve()
    while True:
        if _safe_is_dir(cur / ".wally"):
            return cur
        if cur.parent == cur:
            return None
        cur = cur.parent


def find_overview(repo: Path, branch: str) -> Path | None:
    candidates = []
    for path in (repo / ".wally" / "plans").glob("*/00-overview.md"):
        if path.parent.name.startswith(("_", ".")):
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except OSError:
            continue
        match = re.search(r"\|\s*(?:Branch|\u5206\u652f)\s*\|\s*`?([^`\n\r|]+)`?\s*\|", text)
        if match and match.group(1).strip() == branch:
            candidates.append(path)
    if not candidates:
        return None
    candidates.sort(key=lambda path: path.stat().st_mtime, reverse=True)
    return candidates[0]


def format_time(value: Any) -> str:
    number = as_int(value)
    if not number:
        return "—"
    # IDE/CLI timestamps are milliseconds since epoch.
    if number > 10_000_000_000:
        number /= 1000
    try:
        return datetime.fromtimestamp(number).strftime("%Y-%m-%d %H:%M:%S")
    except (OSError, OverflowError, ValueError):
        return str(value)


def markdown_prompt(value: Any) -> str:
    text = str(value or "").strip()
    if not text:
        return "_No prompt captured_"
    return (
        text.replace("\\", "\\\\")
        .replace("|", "\\|")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", "<br>")
    )


def prompt_summary(value: Any) -> str:
    text = str(value or "").strip()
    if any(match.lastgroup != "usage" for match in SENSITIVE_PROMPT.finditer(text)):
        return "[Sensitive content hidden]"
    summary = " ".join(text.split())
    return summary if len(summary) <= 120 else summary[:119] + "…"


def format_credit(value: float) -> str:
    return f"{value:.2f}" if value else "—"


def client_label(item: dict) -> str:
    """Resolve the client for a record, tolerating pre-`client` CodeBuddy rows."""
    client = str(item.get("client") or "").strip()
    if client == CLIENT_CURSOR:
        return "Cursor"
    if client == CLIENT_CLAUDE:
        return "Claude"
    if client == CLIENT_ANTIGRAVITY:
        return "Antigravity"
    if client == CLIENT_CODEX:
        if item.get("agent_type") == "guardian":
            return "Codex / guardian approval agent"
        return "Codex / subagent" if item.get("agent_kind") == "subagent" else "Codex / main session"
    if client == CLIENT_CODEBUDDY or item.get("source") in CODEBUDDY_SOURCES:
        return "CodeBuddy"
    return "—"


def _usage(item: dict) -> dict:
    usage = item.get("usage")
    return usage if isinstance(usage, dict) else {}


def record_client(item: dict) -> str:
    """Client identity. CodeBuddy rows written before ``client`` existed keep only ``source``."""
    client = str(item.get("client") or "").strip()
    if client in (CLIENT_CURSOR, CLIENT_CODEX, CLIENT_CODEBUDDY, CLIENT_CLAUDE):
        return client
    if item.get("source") in CODEBUDDY_SOURCES:
        return CLIENT_CODEBUDDY
    return client or str(item.get("source") or "")


def _scope(row: dict) -> tuple:
    """Request ids are local to this client, session and agent."""
    return (record_client(row), row.get("session_id"), row.get("thread_id") or row.get("session_id") or "",
            row.get("agent_kind") or ("subagent" if row.get("parent_thread_id") else "main"),
            row.get("agent_type") or "")


def _turn_rows(requests: list[dict], *, legacy_turns: bool = False):
    """Identify legacy runs before redaction. Never infer a turn from a summary."""
    previous = None
    for item in requests:
        scope = _scope(item)
        if (item.get("root_turn_id") or item.get("turn_id")
                or scope[0] == CLIENT_CURSOR or not item.get("request_id")):
            previous = None
            yield item
            continue
        prompt = str(item.get("prompt") or "").strip()
        # Placeholder text and truncated summaries are shared by unrelated prompts.
        can_group = (prompt and scope[0] != CLIENT_CODEX and not legacy_turns
                     and not item.get("covered_request_ids") and _call_count(item) == 1
                     and prompt not in ("[\u542b\u654f\u611f\u4fe1\u606f\uff0c\u5df2\u9690\u85cf]", "[Sensitive content hidden]")
                     and not (len(prompt) == 120 and prompt.endswith("…")))
        if can_group and previous and previous[:2] == (scope, prompt):
            fallback = previous[2]
        else:
            fallback = "request:" + str(item["request_id"])
        previous = (scope, prompt, fallback) if can_group else None
        yield dict(item, turn_id=fallback)


def _observation(row: dict) -> dict:
    usage = _usage(row)
    if (not usage or row.get("observed") is False or row.get("usage_reported") is False
            or usage.get("usage_reported") is False):
        return dict(row, observed=False, usage={})
    return row


def _group_rows(requests: list[dict], *, by_slice: bool) -> list[dict]:
    groups: dict[tuple, list[dict]] = {}
    for item in _turn_rows(requests):
        turn = item.get("root_turn_id") or item.get("turn_id")
        if record_client(item) == CLIENT_CURSOR:
            turn = item.get("request_id") or turn
        # Anonymous legacy rows have no shared identity. Keep this key in memory only.
        key = (_scope(item), turn or object())
        if by_slice:
            # Pending ids must remain replaceable individually when usage arrives.
            pending_id = item.get("request_id") if item.get("observed") is False else None
            key += (item.get("phase"), item.get("model") or "unknown", pending_id,
                    item.get("_segment"), item.get("boundary_unverified"))
        groups.setdefault(key, []).append(item)
    return [_merge_turn(group) for group in groups.values()]


def rollup_turns(requests: list[dict]) -> list[dict]:
    """Combine model and phase slices only for display."""
    return _group_rows(requests, by_slice=False)


def _call_count(item: dict) -> int:
    """Cursor exposes a generation or usage event, never hidden model calls."""
    if item.get("observed") is False:
        return 0
    if record_client(item) == CLIENT_CURSOR:
        return 1
    value = item.get("request_count", item.get("_calls"))
    if isinstance(value, str) and value.isascii() and value.isdecimal():
        value = as_int(value)
    return value if type(value) is int and value > 0 else 1


def _covered_ids(item: dict) -> list[str]:
    covered = item.get("covered_request_ids")
    if isinstance(covered, list):
        seen: dict[str, None] = {}
        for raw in [item.get("request_id"), *covered]:
            rid = str(raw or "")
            if rid:
                seen[rid] = None
        if seen:
            return list(seen)
    rid = str(item.get("request_id") or "")
    return [rid] if rid else []


def _merge_turn(group: list[dict]) -> dict:
    if len(group) == 1:
        return group[0]
    usage = {
        "input_tokens": 0,
        "uncached_input_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "credit": 0.0,
    }
    if any("offload_saved_tokens" in _usage(r) for r in group):
        usage["offload_saved_tokens"] = 0
    reasoning = None
    models: list[str] = []
    prompt = ""
    started = None
    covered: dict[str, None] = {}
    calls = 0
    for item in group:
        raw = _usage(item)
        for key in usage:
            if key == "credit":
                usage[key] += as_float(raw.get(key))
            else:
                usage[key] += as_int(raw.get(key))
        if "reasoning_output_tokens" in raw:
            reasoning = as_int(reasoning) + as_int(raw.get("reasoning_output_tokens"))
        model = str(item.get("model") or "").strip()
        if model and model not in models:
            models.append(model)
        if not prompt and str(item.get("prompt") or "").strip():
            prompt = str(item.get("prompt") or "")
        stamp = as_int(item.get("started_at"))
        if stamp and (started is None or stamp < started):
            started = stamp
        calls += _call_count(item)
        for rid in _covered_ids(item):
            covered[rid] = None
    if reasoning is not None:
        usage["reasoning_output_tokens"] = reasoning
    merged = dict(group[0])
    merged["prompt"] = prompt or group[0].get("prompt") or ""
    merged["model"] = " / ".join(models) if models else group[0].get("model")
    if started is not None:
        merged["started_at"] = started
    if calls:
        merged.pop("observed", None)
        merged.pop("usage_reported", None)
    if not merged.get("boundary_unverified"):
        merged["last_started_at"] = max(as_int(r.get("last_started_at") or r.get("started_at")) for r in group)
    merged["usage"] = usage
    merged["_calls"] = calls
    merged["request_count"] = calls
    merged["covered_request_ids"] = list(covered)
    return merged


def render(requests: list[dict], token_rel: str, collection: dict | None = None,
           warning: str = "") -> str:
    rows = []
    totals: dict[str, float] = {
        "input_tokens": 0,
        "uncached_input_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
        "output_tokens": 0,
        "reasoning_output_tokens": 0,
        "total_tokens": 0,
        "credit": 0.0,
    }
    turns, _, _ = _split_identities(rollup_turns(requests), {})
    unobserved_turns = 0
    for index, item in enumerate(turns, 1):
        usage = _usage(item)
        unobserved = item.get("observed") is False
        if unobserved:
            unobserved_turns += 1
        else:
            for key in totals:
                if key == "credit":
                    if item.get("client") not in (CLIENT_CODEX, CLIENT_CLAUDE):
                        totals[key] += as_float(usage.get(key))
                else:
                    totals[key] += as_int(usage.get(key))
        prompt = markdown_prompt(escape(prompt_summary(item.get("prompt")), quote=False))
        if unobserved:
            prompt += "<br>_unobserved_"
        calls = _call_count(item)
        if calls > 1:
            prompt += f"<br>_Aggregated {calls} model calls for this turn_"
        raw_sid = str(item.get("session_id") or "").strip().replace("|", "\\|")
        sid_cell = f"`{raw_sid}`" if raw_sid else "—"
        if unobserved:
            rows.append(
                "| {idx} | {client} | {sid} | {time} | {prompt} | `{model}` | "
                "unobserved | unobserved | unobserved | unobserved | unobserved | unobserved | unobserved | — |\n".format(
                    idx=index,
                    client=client_label(item),
                    sid=sid_cell,
                    time=format_time(item.get("started_at")),
                    prompt=prompt,
                    model=str(item.get("model") or "unknown").replace("|", "\\|"),
                )
            )
            continue
        rows.append(
            "| {idx} | {client} | {sid} | {time} | {prompt} | `{model}` | {inp:,} | "
            "{miss:,} | {read:,} | {write:,} | {out:,} | {reasoning} | {total:,} | {credit} |\n".format(
                idx=index,
                client=client_label(item),
                sid=sid_cell,
                time=format_time(item.get("started_at")),
                prompt=prompt,
                model=str(item.get("model") or "unknown").replace("|", "\\|"),
                inp=as_int(usage.get("input_tokens")),
                miss=as_int(usage.get("uncached_input_tokens")),
                read=as_int(usage.get("cache_read_tokens")),
                write=as_int(usage.get("cache_write_tokens")),
                out=as_int(usage.get("output_tokens")),
                reasoning=(f'{as_int(usage["reasoning_output_tokens"]):,}'
                           if "reasoning_output_tokens" in usage else "—"),
                total=as_int(usage.get("total_tokens")),
                credit=("—" if item.get("client") in (CLIENT_CODEX, CLIENT_CLAUDE, CLIENT_ANTIGRAVITY)
                        else format_credit(as_float(usage.get("credit")))),
            )
        )

    if not rows:
        rows.append("| _No records collected_ | — | — | — | — | — | — | — | — | — | — | — | — | — |\n")
    else:
        model_requests = sum(_call_count(item) for item in requests if item.get("observed") is not False)
        summary = f"Records: {len(turns)} turns"
        if unobserved_turns:
            summary += f"(unobserved {unobserved_turns})"
        if model_requests != len(turns) - unobserved_turns:
            summary += f"(model requests {model_requests})"
        if unobserved_turns == len(turns):
            rows.append(
                "| **Total** | — | — | — | **{}** | — | — | — | — | — | — | — | **—** | **—** |\n".format(
                    summary,
                )
            )
        else:
            rows.append(
                "| **Total** | — | — | — | **{}** | — | {:,} | {:,} | {:,} | {:,} | "
                "{:,} | {:,} | **{:,}** | **{}** |\n".format(
                    summary,
                    int(totals["input_tokens"]),
                    int(totals["uncached_input_tokens"]),
                    int(totals["cache_read_tokens"]),
                    int(totals["cache_write_tokens"]),
                    int(totals["output_tokens"]),
                    int(totals["reasoning_output_tokens"]),
                    int(totals["total_tokens"]),
                    format_credit(totals["credit"]),
                )
            )

    detail_note = f"Usage by phase and model is in this task's `{token_rel}`."
    cache_read_total = int(totals["cache_read_tokens"])
    total_tokens_val = int(totals["total_tokens"])
    effective_total = (
        int(totals["uncached_input_tokens"])
        + int(totals["cache_write_tokens"])
        + int(totals["output_tokens"])
    )
    effective_note = ""
    if cache_read_total > 0 and total_tokens_val > 0 and unobserved_turns < len(turns):
        cache_pct = cache_read_total * 100.0 / total_tokens_val
        effective_note = (
            f"> Effective usage (uncached input + cache write + output): {effective_total:,} tokens; "
            f"cache read: {cache_read_total:,} tokens ({cache_pct:.1f}% of total tokens; multi-step tool calls re-read cached context).\n"
        )

    return (
        "{start}\n"
        "| # | Client | Session | Time | Prompt | Model | Total input | Uncached input | Cache read | "
        "Cache write | Output | of which reasoning | Tokens | Credit |\n"
        "|---|--------|---------|------|--------|------|----------|------------|--------|"
        "--------|------|----------------|--------|--------|\n"
        "{rows}"
        "\n{health}{effective_note}\n"
        "> Accounting: `Total input = Uncached input + Cache read + Cache write`; "
        "`Tokens = Total input + Output`; reasoning is part of output and is not counted twice. {detail_note}\n"
        "> Granularity: one row = one user conversation turn, matching one Cursor `generation_id`. "
        "Cursor hook usage is deduplicated by turn, and team exports are counted by usage event. "
        "Codex groups by thread and `root_turn_id`. Other clients use native turn IDs when available. "
        "**Sum** calls within a turn into one row, including each call's cache reads. "
        "Codex, Cursor and Antigravity Credit is `—`; no cost estimate is made.\n"
        "> Snapshot: only persisted, collected usage at report generation; later requests are excluded.\n"
        "{end}\n"
    ).format(start=START, rows="".join(rows), end=END, detail_note=detail_note,
             effective_note=effective_note,
             health=render_health(requests, collection or {}, warning))


def _audit_totals(rows: list[dict]) -> tuple[int, int]:
    calls = sum(_call_count(r) for r in rows)
    tokens = sum(as_int(_usage(r).get("total_tokens")) for r in rows if _call_count(r))
    return calls, tokens


def render_health(requests: list[dict], collection: dict, warning: str) -> str:
    lines = []
    mode = collection.get("mode")
    for label, group, archives in (
        ("Unassigned phase", [r for r in requests if r.get("phase") == "unassigned"], []),
        ("Excluded history outside task intervals", collection.get("excluded") or [], collection.get("excluded_archives") or []),
    ):
        if group or archives:
            n, tokens = _audit_totals(group)
            for batch in archives:
                n += batch["request_count"]
                tokens += batch["total_tokens"]
            lines.append(f"> {label} / {n} requests / {tokens:,} tokens")
    if any(r.get("boundary_unverified") for r in requests):
        lines.append("> Unverified legacy aggregate boundaries. Kept original totals. Rescan with complete logs.")
    codex = [r for r in requests if r.get("client") == CLIENT_CODEX and _call_count(r)]
    if codex:
        main = [r for r in codex if r.get("agent_kind") != "subagent" and r.get("agent_type") != "guardian"]
        sub = [r for r in codex if r.get("agent_kind") == "subagent" and r.get("agent_type") != "guardian"]
        guardian = [r for r in codex if r.get("agent_type") == "guardian"]
        def calls(rows):
            return sum(map(_call_count, rows))

        def count(rows):
            return sum(as_int((r.get("usage") or {}).get("total_tokens")) for r in rows)
        approvals = f"Guardian approvals {calls(guardian)} model requests / {count(guardian):,} tokens. " if guardian else ""
        lines.append(f"> Codex main session {calls(main)} observed model requests / {count(main):,} tokens. "
                     f"Subagents {calls(sub)} model requests / {count(sub):,} tokens. {approvals}Total {calls(codex)} model requests / {count(codex):,} tokens.")
    status_labels = {"ok": "collected snapshot", "partial": "partial data", "missing": "missing log",
                     "unsupported": "legacy cumulative logs unsupported", "pending": "waiting for persisted usage"}
    sessions = (collection.get("codex") or {}).get("sessions", {})
    for session, health in sessions.items():
        label = status_labels.get(health.get("status"), "unknown collection status")
        sources = ", ".join(f'{x.get("thread_id", "?")}: {status_labels.get(x.get("status"), "unknown")}'
                           for x in health.get("sources", []))
        lines.append(f"> Codex collection status: {label} (root session {session}, as of {health.get('as_of', 'unknown')}).")
        if sources:
            lines.append("> Thread status: " + sources + ".")
        discovery = health.get("guardian_discovery", {})
        if discovery.get("status") != "ok":
            lines.append("> Guardian discovery is incomplete or unverified; the snapshot may omit internal approval usage.")
    if not sessions and mode != "offline":
        lines.append("> Codex collection status: not registered; usage cannot be assumed complete or zero.")
    if warning:
        lines.append("> Collection note: " + warning)
    if not requests:
        lines.append("> No usage records collected; this does not mean complete zero usage.")
    return "\n".join(lines) + "\n"


# ---------------------------------------------------------------------------
# Zero-Hook Offline Scanners (CodeBuddy IDE/CLI, Codex, Claude Code)
# ---------------------------------------------------------------------------

_CB_IDE_DATA_ROOTS = (
    "Library/Application Support/CodeBuddyExtension/Data",
    ".config/CodeBuddyExtension/Data",
    "AppData/Roaming/CodeBuddyExtension/Data",
)


def _parse_iso_ms(raw: Any, *, default_zone=None) -> int:
    if isinstance(raw, (int, float)):
        val = int(raw)
        return val if val > 10**12 else val * 1000
    if isinstance(raw, str) and raw.strip():
        text = raw.strip()
        if text.endswith("Z"):
            text = text[:-1] + "+00:00"
        try:
            instant = datetime.fromisoformat(text)
            if instant.tzinfo is None and default_zone is not None:
                instant = instant.replace(tzinfo=default_zone)
            return int(instant.timestamp() * 1000)
        except ValueError:
            try:
                return int(datetime.strptime(text, "%Y-%m-%d %H:%M:%S").timestamp() * 1000)
            except ValueError:
                return 0
    return 0


def _extract_detail_token(container: Any, *keys: str) -> int:
    if isinstance(container, dict):
        for k in keys:
            val = as_int(container.get(k))
            if val:
                return val
    elif isinstance(container, list):
        total = 0
        for item in container:
            if isinstance(item, dict):
                for k in keys:
                    val = as_int(item.get(k))
                    if val:
                        total += val
                        break
        return total
    return 0


def _normalize_offline_usage(raw: dict) -> dict:
    if not isinstance(raw, dict):
        return {
            "input_tokens": 0, "uncached_input_tokens": 0,
            "cache_read_tokens": 0, "cache_write_tokens": 0,
            "output_tokens": 0, "reasoning_output_tokens": 0,
            "total_tokens": 0, "credit": 0.0,
        }
    in_details = raw.get("inputTokensDetails") or raw.get("prompt_tokens_details")
    out_details = raw.get("outputTokensDetails") or raw.get("completion_tokens_details")
    cache_read = as_int(
        raw.get("cache_read_tokens")
        or raw.get("cached_input_tokens")
        or raw.get("cache_read_input_tokens")
        or raw.get("cacheTokens")
        or raw.get("prompt_cache_hit_tokens")
    ) or _extract_detail_token(in_details, "cached_tokens", "cache_read_tokens")
    cache_write = as_int(
        raw.get("cache_write_tokens")
        or raw.get("cache_write_input_tokens")
        or raw.get("cache_creation_input_tokens")
        or raw.get("cachedWriteTokens")
        or raw.get("prompt_cache_write_tokens")
    ) or _extract_detail_token(in_details, "cache_write_tokens", "cache_creation_tokens")
    out = as_int(raw.get("output_tokens") or raw.get("outputTokens") or raw.get("completion_tokens"))
    reasoning = as_int(
        raw.get("reasoning_output_tokens")
        or raw.get("reasoningTokens")
        or raw.get("completion_thinking_tokens")
    ) or _extract_detail_token(out_details, "reasoning_tokens", "thinking_tokens")
    if "uncached_input_tokens" in raw and "input_tokens" not in raw:
        uncached = as_int(raw.get("uncached_input_tokens"))
        inp = uncached + cache_read + cache_write
    else:
        inp = as_int(raw.get("input_tokens") or raw.get("inputTokens") or raw.get("prompt_tokens"))
        uncached = (
            as_int(raw.get("cachedMissTokens") or raw.get("prompt_cache_miss_tokens"))
            or max(0, inp - cache_read - cache_write)
        )
    total = as_int(raw.get("total_tokens") or raw.get("totalTokens")) or (inp + out)
    credit = as_float(raw.get("credit"))
    return {
        "input_tokens": inp,
        "uncached_input_tokens": uncached,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "output_tokens": out,
        "reasoning_output_tokens": reasoning,
        "total_tokens": total,
        "credit": credit,
    }


def _task_opening(text: str) -> int:
    opened = re.search(r"(?m)^<!-- wally:token-opened-at: ([^\n]+?) -->$", text)
    if not opened:
        opened = re.search(r"(?m)^\|\s*01\s*\|\s*Clarify\s*\|\s*([^|\n]+)", text)
    return _parse_iso_ms(opened.group(1).strip()) if opened else 0


def parse_task_window_ms(overview: Path, since_arg: str = "", until_arg: str = "") -> tuple[int, int]:
    now_ms = int(time.time() * 1000)
    text = overview.read_text(encoding="utf-8")
    start_ms = _task_opening(text)
    if not start_ms:
        raise ValueError("Task opening time is missing or invalid in 00-overview.md.")
    since_ms = _parse_iso_ms(since_arg) if since_arg else start_ms
    until_ms = _parse_iso_ms(until_arg) if until_arg else now_ms
    start_ms, end_ms = max(start_ms, since_ms), min(until_ms, now_ms)
    if not since_ms or not until_ms or start_ms > end_ms:
        raise ValueError("Invalid token report time window.")
    return start_ms, end_ms


def _clean_prompt_text(text: str) -> str:
    if not text:
        return ""
    m = re.search(r"<user_query>\s*(.*?)\s*</user_query>", text, re.DOTALL)
    if m:
        return m.group(1).strip()
    cleaned = re.sub(r"<system-reminder\b.*?</system-reminder>", "", text, flags=re.DOTALL).strip()
    return cleaned or text.strip()


def _extract_content_text(content: Any) -> str:
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts = []
        for item in content:
            if isinstance(item, dict) and item.get("type") in ("text", "input_text") and item.get("text"):
                parts.append(str(item["text"]))
            elif isinstance(item, str) and item.strip():
                parts.append(item.strip())
        return "\n".join(parts).strip()
    return ""


def _repo_path_variants(repo: Path) -> set[str]:
    variants = {str(repo), str(repo.resolve())}
    for v in list(variants):
        if v.startswith("/private/tmp/"):
            variants.add(v[len("/private"):])
        elif v.startswith("/tmp/"):
            variants.add("/private" + v)
    return {v.rstrip("/") for v in variants if v}


def _is_relative_to(child: Path, parent: Path) -> bool:
    try:
        child.relative_to(parent)
        return True
    except ValueError:
        return False


def _ancestor_repo_paths(repo: Path, max_depth: int = 3) -> list[Path]:
    """Return bounded parent directories of repo strictly deeper than $HOME and /."""
    try:
        resolved_repo = repo.resolve()
    except OSError:
        resolved_repo = repo
    home_variants = _repo_path_variants(_client_home()) | _repo_path_variants(Path.home())
    home_paths = [Path(hv) for hv in home_variants]
    ancestors: list[Path] = []
    cur = resolved_repo.parent
    for _ in range(max_depth):
        if cur == cur.parent:
            break
        cur_variants = _repo_path_variants(cur)
        if cur_variants & home_variants:
            break
        if any(_is_relative_to(hp, cur) for hp in home_paths):
            break
        ancestors.append(cur)
        cur = cur.parent
    return ancestors


def _ancestor_path_variants(repo: Path, max_depth: int = 3) -> set[str]:
    variants: set[str] = set()
    for anc in _ancestor_repo_paths(repo, max_depth=max_depth):
        variants.update(_repo_path_variants(anc))
    return variants


def _project_slugs(variants: set[str]) -> set[str]:
    slugs = {p.replace("/", "-") for p in variants}
    slugs.update(re.sub(r"[^A-Za-z0-9-]", "-", p) for p in variants)
    return slugs | {slug.lstrip("-") for slug in slugs}


def scan_codebuddy_offline(repo: Path, branch: str, start_ms: int, end_ms: int) -> list[dict]:
    records: list[dict] = []
    variants = _repo_path_variants(repo)
    hashes = {hashlib.md5(v.encode("utf-8")).hexdigest() for v in variants}
    target_sid = _ACTIVE_TARGET_SESSION or os.environ.get("CODEBUDDY_SESSION_ID", "").strip()
    ancestor_variants = _ancestor_path_variants(repo) if target_sid else set()
    ancestor_hashes = (
        {hashlib.md5(v.encode("utf-8")).hexdigest() for v in ancestor_variants} - hashes
        if ancestor_variants else set()
    )

    # 1. CodeBuddy IDE: history/<md5(repo_path)>/<session_id>/index.json
    home = _client_home()
    roots = [home / rel for rel in _CB_IDE_DATA_ROOTS]
    env_dir = os.environ.get("CODEBUDDY_EXTENSION_DATA")
    if env_dir:
        roots.append(Path(env_dir))
    ide_patterns = [f"*/CodeBuddyIDE/*/history/{ws_hash}/*/index.json" for ws_hash in hashes]
    if target_sid and ancestor_hashes:
        ide_patterns.extend(
            f"*/CodeBuddyIDE/*/history/{ws_hash}/{target_sid}/index.json"
            for ws_hash in ancestor_hashes
        )
    for root in roots:
        if not _safe_is_dir(root):
            continue
        for pat in ide_patterns:
            for idx_path in _safe_glob(root, pat):
                try:
                    if idx_path.stat().st_mtime * 1000 < start_ms - 3600_000:
                        continue
                    data = json.loads(idx_path.read_text(encoding="utf-8", errors="replace"))
                except (OSError, ValueError) as exc:
                    if isinstance(exc, OSError):
                        _record_permission_denied(idx_path, exc)
                    continue
                if not isinstance(data, dict) or not isinstance(data.get("requests"), list):
                    continue
                session_id = idx_path.parent.name
                meta_map = {
                    m["id"]: m for m in (data.get("messages") or [])
                    if isinstance(m, dict) and m.get("id")
                }
                msg_cache: dict[str, dict] = {}

                def _read_msg(mid: str, sdir: Path = idx_path.parent, msg_cache: dict[str, dict] = msg_cache) -> dict:
                    if mid not in msg_cache:
                        try:
                            val = json.loads((sdir / "messages" / f"{mid}.json").read_text(encoding="utf-8", errors="replace"))
                            msg_cache[mid] = val if isinstance(val, dict) else {}
                        except (OSError, ValueError):
                            msg_cache[mid] = {}
                    return msg_cache[mid]

                for req in data["requests"]:
                    if not isinstance(req, dict) or not req.get("id") or not isinstance(req.get("usage"), dict):
                        continue
                    ts = _parse_iso_ms(req.get("startedAt"))
                    if ts and (ts < start_ms or ts > end_ms):
                        continue
                    usage = _normalize_offline_usage(req["usage"])
                    if usage["total_tokens"] <= 0:
                        continue
                    refs = req.get("messages") or []
                    prompt, model, turn_id = "", "unknown", ""
                    for mid in reversed(list(refs)):
                        role = meta_map.get(mid, {}).get("role")
                        if role == "user" and not turn_id:
                            turn_id = str(mid)
                            mobj = _read_msg(mid)
                            raw_body = mobj.get("message")
                            body = json.loads(raw_body) if isinstance(raw_body, str) else (raw_body if isinstance(raw_body, dict) else {})
                            prompt = _clean_prompt_text(_extract_content_text(body.get("content")))
                        elif role == "assistant" and model == "unknown":
                            mobj = _read_msg(mid)
                            try:
                                extra = json.loads(mobj.get("extra") or "{}")
                            except ValueError:
                                extra = {}
                            if isinstance(extra, dict):
                                model = str(extra.get("modelName") or extra.get("modelId") or "unknown")
                    records.append({
                        "request_id": str(req["id"]),
                        "session_id": session_id,
                        "branch": branch,
                        "client": CLIENT_CODEBUDDY,
                        "source": "ide_index",
                        "turn_id": turn_id,
                        "transcript_path": str(idx_path),
                        "started_at": ts,
                        "prompt": prompt,
                        "model": model,
                        "usage": usage,
                    })

    # 2. CodeBuddy CLI: ~/.codebuddy/projects/<dashed-repo-path>/*.jsonl
    cli_root = home / ".codebuddy" / "projects"
    if _safe_is_dir(cli_root):
        slugs = _project_slugs(variants)
        cli_targets = [(slug, "*.jsonl") for slug in slugs]
        if target_sid and ancestor_variants:
            anc_slugs = _project_slugs(ancestor_variants) - slugs
            cli_targets.extend((slug, f"{target_sid}.jsonl") for slug in anc_slugs)
        for slug, pat in cli_targets:
            proj_dir = cli_root / slug
            if not _safe_is_dir(proj_dir):
                continue
            for jpath in _safe_glob(proj_dir, pat):
                try:
                    if jpath.stat().st_mtime * 1000 < start_ms - 3600_000:
                        continue
                    msgs = []
                    for ln in jpath.read_text(encoding="utf-8", errors="replace").splitlines():
                        try:
                            obj = json.loads(ln)
                            if isinstance(obj, dict):
                                msgs.append(obj)
                        except ValueError:
                            continue
                except OSError as exc:
                    _record_permission_denied(jpath, exc)
                    continue
                by_id = {m["id"]: m for m in msgs if m.get("id")}
                cli_by_req: dict[str, dict] = {}
                for m in msgs:
                    entry_kind = m.get("role") or m.get("type")
                    if entry_kind not in ("assistant", "function_call", "reasoning") or not m.get("id"):
                        continue
                    ts = _parse_iso_ms(m.get("timestamp") or m.get("createdAt"))
                    if ts and (ts < start_ms or ts > end_ms):
                        continue
                    usage = {}
                    provider = m.get("providerData") if isinstance(m.get("providerData"), dict) else {}
                    raw_u = provider.get("rawUsage") if isinstance(provider.get("rawUsage"), dict) else {}
                    for container, key in ((provider, "usage"), (provider, "rawUsage"), (m.get("message"), "usage")):
                        if isinstance(container, dict) and isinstance(container.get(key), dict):
                            u = _normalize_offline_usage(container[key])
                            if u["total_tokens"] > 0:
                                if not u["credit"] and raw_u:
                                    u["credit"] = as_float(raw_u.get("credit"))
                                usage = u
                                break
                    if not usage:
                        continue
                    prompt = turn_id = ""
                    seen: set[str] = set()
                    node = by_id.get(str(m.get("parentId") or ""))
                    while isinstance(node, dict) and str(node.get("id") or "") not in seen:
                        seen.add(str(node.get("id") or ""))
                        if node.get("role") == "user":
                            turn_id = str(node.get("id") or "")
                            prompt = _clean_prompt_text(_extract_content_text(node.get("content")))
                            break
                        node = by_id.get(str(node.get("parentId") or ""))
                    req_id = str(provider.get("messageId") or str(m["id"]).split(":")[0]).strip() or str(m["id"])
                    prev = cli_by_req.get(req_id)
                    if prev is not None and m.get("role") != "assistant":
                        continue
                    cli_by_req[req_id] = {
                        "request_id": req_id,
                        "session_id": jpath.stem,
                        "branch": branch,
                        "client": CLIENT_CODEBUDDY,
                        "source": "cli_jsonl",
                        "turn_id": turn_id or (prev.get("turn_id", "") if prev else ""),
                        "transcript_path": str(jpath),
                        "started_at": ts,
                        "prompt": prompt or (prev.get("prompt", "") if prev else ""),
                        "model": str(m.get("model") or provider.get("model") or provider.get("requestModelName") or "unknown"),
                        "usage": usage,
                    }
                records.extend(cli_by_req.values())
    return records


def codex_opening_time(repo: Path, opened_at: datetime) -> datetime:
    """Find the still-active root turn if Codex supplied its current thread."""
    thread_id = os.environ.get("CODEX_THREAD_ID", "").strip()
    if not thread_id:
        return opened_at
    allowed_variants = _repo_path_variants(repo) | _ancestor_path_variants(repo)
    home = Path(os.environ.get("CODEX_HOME") or _client_home() / ".codex")
    for path in _accessible_logs(home / "sessions", "**/rollout-*.jsonl"):
        if not path.stem.endswith("-" + thread_id):
            continue
        active = None
        try:
            with path.open(encoding="utf-8") as fh:
                meta = json.loads(fh.readline()).get("payload", {})
                if (meta.get("id") != thread_id
                        or not (_repo_path_variants(Path(meta.get("cwd") or "/")) & allowed_variants)):
                    continue
                for line in fh:
                    try:
                        row = json.loads(line)
                    except ValueError:
                        continue
                    if row.get("type") != "event_msg":
                        continue
                    event = row.get("payload") or {}
                    if event.get("type") == "task_started":
                        stamp = _parse_iso_ms(row.get("timestamp"))
                        active = datetime.fromtimestamp(stamp / 1000).astimezone() if stamp else None
                    elif event.get("type") in ("task_complete", "turn_aborted"):
                        active = None
        except (OSError, ValueError, AttributeError):
            continue
        if active and active <= opened_at:
            return active
    return opened_at


def scan_codex_offline(repo: Path, branch: str, start_ms: int, end_ms: int) -> list[dict]:
    records: list[dict] = []
    variants = _repo_path_variants(repo)
    target_sid = _ACTIVE_TARGET_SESSION or os.environ.get("CODEX_THREAD_ID", "").strip()
    allowed_variants = variants | (_ancestor_path_variants(repo) if target_sid else set())
    codex_home = Path(os.environ.get("CODEX_HOME") or _client_home() / ".codex")
    if not _safe_is_dir(codex_home):
        return records
    for folder in (codex_home / "sessions", codex_home / "archived_sessions"):
        if not _safe_is_dir(folder):
            continue
        for jpath in _safe_glob(folder, "**/*.jsonl"):
            try:
                if jpath.stat().st_mtime * 1000 < start_ms - 3600_000:
                    continue
                with jpath.open("r", encoding="utf-8", errors="replace") as fh:
                    first_line = fh.readline()
                    if not first_line:
                        continue
                    meta_row = json.loads(first_line)
                    if meta_row.get("type") != "session_meta" or not isinstance(meta_row.get("payload"), dict):
                        continue
                    meta = meta_row["payload"]
                    cwd = str(meta.get("cwd") or "").rstrip("/")
                    if not cwd:
                        continue
                    cwd_variants = _repo_path_variants(Path(cwd))
                    if not (cwd_variants & allowed_variants):
                        continue
                    lines = fh.read().splitlines()
            except (OSError, ValueError) as exc:
                if isinstance(exc, OSError):
                    _record_permission_denied(jpath, exc)
                continue

            source = meta.get("source")
            sub = source.get("subagent", {}) if isinstance(source, dict) else {}
            spawn = sub.get("thread_spawn", {}) if isinstance(sub, dict) else {}
            thread_id = str(meta.get("id") or "")
            session_id = str(meta.get("session_id") or thread_id)
            parent_tid = str(meta.get("parent_thread_id") or spawn.get("parent_thread_id") or "")
            agent_type = "guardian" if sub.get("other") == "guardian" else ""
            contexts: dict[str, dict] = {}
            cur_turn = ""
            for ln in lines:
                if not ln.strip():
                    continue
                try:
                    row = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(row, dict) or not isinstance(row.get("payload"), dict):
                    continue
                kind = row.get("type")
                payload = row["payload"]
                if kind == "turn_context":
                    cur_turn = str(payload.get("turn_id") or "")
                    ctx = contexts.setdefault(cur_turn, {})
                    ctx["model"] = str(payload.get("model") or "unknown")
                    ctx["root_turn_id"] = str(payload.get("root_turn_id") or cur_turn)
                elif kind == "event_msg" and payload.get("type") == "task_started":
                    cur_turn = str(payload.get("turn_id") or "")
                elif kind == "event_msg" and payload.get("type") == "item_completed":
                    item = payload.get("item") or {}
                    if item.get("type") == "UserMessage" and agent_type != "guardian":
                        t_id = str(payload.get("turn_id") or cur_turn)
                        contexts.setdefault(t_id, {})["prompt"] = prompt_summary(
                            _extract_content_text(item.get("content"))
                        )
                elif kind == "response_item" and agent_type != "guardian":
                    if payload.get("type") == "message" and payload.get("role") == "user":
                        contexts.setdefault(cur_turn, {})["prompt"] = prompt_summary(
                            _extract_content_text(payload.get("content"))
                        )
                elif kind == "token_usage_record":
                    if thread_id and payload.get("thread_id") and payload.get("thread_id") != thread_id:
                        continue
                    resp_id = str(payload.get("response_id") or "")
                    turn_id = str(payload.get("turn_id") or cur_turn)
                    ctx = contexts.get(turn_id, {})
                    root_turn = str(payload.get("root_turn_id") or ctx.get("root_turn_id") or turn_id)
                    if not resp_id:
                        continue
                    ts = _parse_iso_ms(row.get("timestamp"))
                    if ts and (ts < start_ms or ts > end_ms):
                        continue
                    usage = _normalize_offline_usage(payload.get("usage") or {})
                    if usage["total_tokens"] <= 0:
                        continue
                    records.append({
                        "request_id": "codex:" + resp_id,
                        "client": CLIENT_CODEX,
                        "source": "codex_rollout",
                        "session_id": session_id,
                        "branch": branch,
                        "thread_id": thread_id,
                        "turn_id": turn_id,
                        "root_turn_id": root_turn,
                        "parent_thread_id": parent_tid,
                        "agent_kind": "subagent" if parent_tid else "main",
                        **({"agent_type": "guardian"} if agent_type == "guardian" else {}),
                        "started_at": ts,
                        "prompt": ctx.get("prompt") or contexts.get(root_turn, {}).get("prompt", ""),
                        "model": payload.get("model") or ctx.get("model", "unknown"),
                        "usage": usage,
                    })
    return records


def scan_claude_offline(repo: Path, branch: str, start_ms: int, end_ms: int) -> list[dict]:
    records: list[dict] = []
    variants = _repo_path_variants(repo)
    target_sid = _ACTIVE_TARGET_SESSION or os.environ.get("CLAUDE_SESSION_ID", "").strip()
    ancestor_variants = _ancestor_path_variants(repo) if target_sid else set()
    roots: list[Path] = []
    seen_roots: set[str] = set()
    for cand in [_client_home() / ".claude" / "projects"] + (
        [Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects"] if os.environ.get("CLAUDE_CONFIG_DIR") else []
    ):
        try:
            key = str(cand.resolve())
        except OSError:
            key = str(cand)
        if key not in seen_roots:
            seen_roots.add(key)
            roots.append(cand)
    slugs = _project_slugs(variants)
    claude_targets = [(slug, "*.jsonl") for slug in slugs]
    if target_sid and ancestor_variants:
        anc_slugs = _project_slugs(ancestor_variants) - slugs
        claude_targets.extend((slug, f"{target_sid}.jsonl") for slug in anc_slugs)
    for root in roots:
        if not _safe_is_dir(root):
            continue
        for slug, pat in claude_targets:
            proj_dir = root / slug
            if not _safe_is_dir(proj_dir):
                continue
            for jpath in _safe_glob(proj_dir, pat):
                try:
                    if jpath.stat().st_mtime * 1000 < start_ms - 3600_000:
                        continue
                    lines = jpath.read_text(encoding="utf-8", errors="replace").splitlines()
                except OSError as exc:
                    _record_permission_denied(jpath, exc)
                    continue
                last_prompt = turn_id = ""
                by_req: dict[str, dict] = {}
                for idx, ln in enumerate(lines):
                    if not ln.strip():
                        continue
                    try:
                        entry = json.loads(ln)
                    except ValueError:
                        continue
                    if not isinstance(entry, dict):
                        continue
                    msg = entry.get("message") if isinstance(entry.get("message"), dict) else {}
                    role = str(msg.get("role") or entry.get("type") or "").strip()
                    if role == "user" and not entry.get("isMeta"):
                        content = msg.get("content") if msg else entry.get("content")
                        text = _clean_prompt_text(_extract_content_text(content))
                        # A tool result can include screenshots. A user's own
                        # image-only message is still a distinct turn.
                        if not text:
                            parts = content if isinstance(content, list) else []
                            blocks = [p.get("type") for p in parts if isinstance(p, dict)]
                            if "tool_result" in blocks or ("image" not in blocks and "document" not in blocks):
                                continue
                        last_prompt = prompt_summary(text)
                        turn_id = str(entry.get("uuid") or msg.get("id") or f"user:{idx}")
                        continue
                    raw_usage = msg.get("usage") if isinstance(msg.get("usage"), dict) else None
                    if not raw_usage:
                        continue
                    entry_sid = str(entry.get("sessionId") or jpath.stem)
                    entry_branch = str(entry.get("gitBranch") or "").strip()
                    if entry_branch and branch and entry_branch != branch:
                        if not (target_sid and entry_sid == target_sid and _is_default_branch(entry_branch)):
                            continue
                    ts = _parse_iso_ms(entry.get("timestamp"))
                    if ts and (ts < start_ms or ts > end_ms):
                        continue
                    req_id = str(entry.get("requestId") or msg.get("id") or entry.get("uuid") or f"claude-{jpath.stem}-{idx}").strip()
                    usage = _normalize_offline_usage({
                        "uncached_input_tokens": raw_usage.get("input_tokens"),
                        "cache_read_input_tokens": raw_usage.get("cache_read_input_tokens"),
                        "cache_creation_input_tokens": raw_usage.get("cache_creation_input_tokens"),
                        "output_tokens": raw_usage.get("output_tokens"),
                    })
                    if usage["total_tokens"] <= 0:
                        continue
                    by_req[req_id] = {
                        "request_id": req_id,
                        "session_id": entry_sid,
                        "branch": branch,
                        "client": CLIENT_CLAUDE,
                        "source": "claude_offline",
                        "turn_id": turn_id,
                        "transcript_path": str(jpath),
                        "started_at": ts,
                        "prompt": last_prompt,
                        "model": str(msg.get("model") or "unknown"),
                        "usage": usage,
                    }
                records.extend(by_req.values())
    return records


def _antigravity_app_dirs() -> list[Path]:
    names = ("antigravity", "antigravity-cli", "antigravity-ide")
    candidates = [_client_home() / ".gemini" / name for name in names]
    for key in ("ANTIGRAVITY_APP_DATA_DIR", "GEMINI_ANTIGRAVITY_DIR"):
        if os.environ.get(key):
            candidates.append(Path(os.environ[key]).expanduser())
    return candidates


def _antigravity_workspace_conversations_with_status(
    app_dir: Path,
    variants: set[str],
    *,
    target_session_id: str = "",
    ancestor_variants: set[str] | None = None,
    include_ancestors: bool = False,
) -> tuple[set[str], bool]:
    """Resolve Antigravity conversation IDs owned by the target workspace (and bounded ancestors for current session)."""
    db_path = app_dir / "conversation_summaries.db"
    rows = None
    try:
        if not _safe_is_file(db_path):
            return set(), False
        for uri in (
            db_path.as_uri() + "?mode=ro",
            db_path.as_uri() + "?mode=ro&immutable=1",
        ):
            conn = None
            try:
                conn = sqlite3.connect(uri, uri=True, timeout=1.0)
                rows = conn.execute(
                    "SELECT conversation_id, workspace_uris, parent_conversation_id FROM conversation_summaries"
                ).fetchall()
                break
            except sqlite3.Error:
                rows = None
            finally:
                if conn is not None:
                    try:
                        conn.close()
                    except sqlite3.Error:
                        pass
        if rows is None:
            return set(), False
    except OSError as exc:
        _record_permission_denied(db_path, exc)
        return set(), False

    matched: set[str] = set()
    parents: dict[str, str] = {}
    anc_set = ancestor_variants or set()
    for conv_id, raw_uris, parent_id in rows:
        cid = str(conv_id or "").strip()
        if not cid:
            continue
        if parent_id:
            parents[cid] = str(parent_id).strip()
        if not raw_uris:
            continue
        try:
            uris = json.loads(raw_uris) if isinstance(raw_uris, str) else raw_uris
        except ValueError:
            continue
        if not isinstance(uris, list):
            continue
        for uri in uris:
            if not isinstance(uri, str):
                continue
            path_str = unquote(uri)
            if path_str.startswith("file://"):
                path_str = path_str[len("file://"):]
            if not path_str:
                continue
            uri_variants = _repo_path_variants(Path(path_str))
            if uri_variants & variants:
                matched.add(cid)
                break
            if anc_set and (uri_variants & anc_set) and (include_ancestors or (target_session_id and cid == target_session_id)):
                matched.add(cid)
                break

    # Include direct/nested subagent conversations belonging to a matched parent conversation.
    changed = True
    while changed:
        changed = False
        for cid, pid in parents.items():
            if pid in matched and cid not in matched:
                matched.add(cid)
                changed = True
    return matched, True


def _antigravity_workspace_conversations(
    app_dir: Path,
    variants: set[str],
    *,
    target_session_id: str = "",
    ancestor_variants: set[str] | None = None,
) -> set[str]:
    """Resolve Antigravity conversation IDs strictly owned by the target workspace."""
    matched, _ = _antigravity_workspace_conversations_with_status(
        app_dir,
        variants,
        target_session_id=target_session_id,
        ancestor_variants=ancestor_variants,
    )
    return matched


def scan_antigravity_offline(repo: Path, branch: str, start_ms: int, end_ms: int) -> list[dict]:
    """Scan Antigravity local transcripts strictly bound to the target workspace."""
    records: list[dict] = []
    variants = _repo_path_variants(repo)
    target_sid = _ACTIVE_TARGET_SESSION or os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
    ancestor_variants = _ancestor_path_variants(repo) if target_sid else set()
    app_dirs = _antigravity_app_dirs()
    seen_dirs: set[str] = set()
    for app_dir in app_dirs:
        key = str(app_dir)
        brain_root = app_dir / "brain"
        if key in seen_dirs:
            continue
        seen_dirs.add(key)
        owned_convs, db_readable = _antigravity_workspace_conversations_with_status(
            app_dir,
            variants,
            target_session_id=target_sid,
            ancestor_variants=ancestor_variants,
        )
        if not db_readable and target_sid and target_sid not in owned_convs:
            direct_tpath = brain_root / target_sid / ".system_generated" / "logs" / "transcript.jsonl"
            if _safe_is_file(direct_tpath):
                owned_convs.add(target_sid)
        if not owned_convs:
            continue
        for conv_id in sorted(owned_convs):
            tpath = brain_root / conv_id / ".system_generated" / "logs" / "transcript.jsonl"
            try:
                if tpath.stat().st_mtime * 1000 < start_ms - 3600_000:
                    continue
                raw_text = tpath.read_text(encoding="utf-8", errors="replace")
            except OSError as exc:
                _record_permission_denied(tpath, exc)
                continue
            last_prompt = turn_id = ""
            for idx, ln in enumerate(raw_text.splitlines()):
                if not ln.strip():
                    continue
                try:
                    entry = json.loads(ln)
                except ValueError:
                    continue
                if not isinstance(entry, dict):
                    continue
                etype = str(entry.get("type") or "")
                if etype == "USER_INPUT":
                    content = str(entry.get("content") or "")
                    m = re.search(r"<USER_REQUEST>\s*(.*?)\s*</USER_REQUEST>", content, re.DOTALL)
                    prompt = m.group(1).strip() if m else content.strip()
                    last_prompt = prompt_summary(prompt)
                    turn_id = str(entry.get("step_index", f"user:{idx}"))
                    continue
                if etype != "PLANNER_RESPONSE":
                    continue
                ts = _parse_iso_ms(entry.get("created_at"))
                if ts and (ts < start_ms or ts > end_ms):
                    continue
                usage = _normalize_offline_usage({
                    "uncached_input_tokens": entry.get("input_tokens"),
                    "cache_read_tokens": entry.get("cache_read_tokens"),
                    "cache_write_tokens": entry.get("cache_write_tokens"),
                    "output_tokens": entry.get("output_tokens"),
                })
                if usage["total_tokens"] <= 0:
                    continue
                step_idx = entry.get("step_index", f"line:{idx}")
                req_id = f"antigravity:{conv_id}:{step_idx}"
                records.append({
                    "request_id": req_id,
                    "session_id": conv_id,
                    "branch": branch,
                    "client": CLIENT_ANTIGRAVITY,
                    "source": "antigravity_transcript",
                    "turn_id": turn_id,
                    "transcript_path": str(tpath),
                    "started_at": ts,
                    "prompt": last_prompt,
                    "model": str(entry.get("model") or "unknown"),
                    "usage": usage,
                })
    return records


def _client_home() -> Path:
    configured = os.environ.get("WALLY_CLIENT_HOME")
    return Path(configured).expanduser() if configured else Path.home()


# User-level Cursor collector. Reports install it; init and task creation do not.
_CURSOR_HOOK_MARKER = "cursor_token_hook.py"
_CURSOR_HOOK_SOURCE = r'''#!/usr/bin/env python3
"""Global user-level Cursor / Grok Build token collector (zero repo pollution)."""
from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import re
import select
import signal
import subprocess
import sys
import time

sys.dont_write_bytecode = True

_HOME = Path(os.environ["WALLY_CLIENT_HOME"]).expanduser() if os.environ.get("WALLY_CLIENT_HOME") else Path.home()
_STATE = _HOME / ".wally" / "wally-init"
STAGE_DIR = _STATE / "cursor_prompts"
USAGE_LOG = _STATE / "cursor_usage.jsonl"


def _summary(value):
    text = str(value or "").strip()
    if any(match.lastgroup != "usage" for match in re.finditer(__SENSITIVE_PATTERN__, text)):
        return "[Sensitive content hidden]"
    summary = " ".join(text.split())
    return summary if len(summary) <= 120 else summary[:119] + "…"


def _install_deadline(sec: float = 2.5) -> None:
    def _abort(_s, _f):
        os._exit(0)
    try:
        signal.signal(signal.SIGALRM, _abort)
        if hasattr(signal, "setitimer") and hasattr(signal, "ITIMER_REAL"):
            signal.setitimer(signal.ITIMER_REAL, sec)
        else:
            signal.alarm(max(1, int(sec)))
    except Exception:
        pass


def _read_stdin_json(timeout_sec: float = 0.8) -> dict:
    try:
        fd = sys.stdin.fileno()
    except Exception:
        try:
            v = json.loads(sys.stdin.read() or "{}")
            return v if isinstance(v, dict) else {}
        except Exception:
            return {}
    chunks: list[bytes] = []
    deadline = time.monotonic() + timeout_sec
    while True:
        rem = deadline - time.monotonic()
        if rem <= 0:
            break
        try:
            r, _, _ = select.select([fd], [], [], rem)
        except Exception:
            break
        if not r:
            break
        try:
            data = os.read(fd, 65536)
        except OSError:
            break
        if not data:
            break
        chunks.append(data)
        try:
            parsed = json.loads(b"".join(chunks).decode("utf-8", "replace"))
            if isinstance(parsed, dict):
                return parsed
        except ValueError:
            continue
    try:
        parsed = json.loads(b"".join(chunks).decode("utf-8", "replace"))
        return parsed if isinstance(parsed, dict) else {}
    except Exception:
        return {}


_SKIP_SCAN_DIRS = frozenset({
    "node_modules", "venv", ".venv", "__pycache__", "target", "dist", "build",
    "vendor", "site-packages", "Library", "Applications",
})


def _has_wally_reporter(path: Path) -> bool:
    try:
        return (path / ".wally" / "scripts" / "token_report.py").is_file()
    except OSError:
        return False


def _has_active_task_branch(repo: Path, branch: str) -> bool:
    if not branch or branch.lower() in ("main", "master", "head"):
        return False
    plans = repo / ".wally" / "plans"
    try:
        if not plans.is_dir():
            return False
        for overview in plans.glob("*/00-overview.md"):
            if overview.parent.name.startswith(("_", ".")):
                continue
            try:
                head = overview.read_text(encoding="utf-8", errors="replace")[:4000]
            except OSError:
                continue
            for ln in head.splitlines():
                if "|" not in ln:
                    continue
                parts = [p.strip() for p in ln.strip().strip("|").split("|")]
                if len(parts) >= 2 and parts[0] in ("\u5206\u652f", "Branch") and parts[1].strip("` ") == branch:
                    return True
    except OSError:
        return False
    return False


def _pending_sync_matches(repo: Path, session_id: str) -> bool:
    p = repo / ".wally" / "local" / "pending_token_sync.json"
    try:
        if not p.is_file():
            return False
        data = json.loads(p.read_text(encoding="utf-8"))
        if not isinstance(data, dict):
            return False
        msid = str(data.get("session_id") or "").strip()
        return not msid or not session_id or msid == session_id
    except Exception:
        return False


def _discover_descendant_wally_repos(root: Path, max_depth: int = 3, max_dirs: int = 200) -> list[Path]:
    found: list[Path] = []
    queue: list[tuple[Path, int]] = [(root, 0)]
    scanned = 0
    while queue and scanned < max_dirs:
        cur, depth = queue.pop(0)
        if depth >= max_depth:
            continue
        try:
            entries = sorted(cur.iterdir(), key=lambda p: p.name)
        except OSError:
            continue
        for child in entries:
            if scanned >= max_dirs:
                break
            name = child.name
            if not name or name.startswith(".") or name in _SKIP_SCAN_DIRS:
                continue
            try:
                if not child.is_dir() or child.is_symlink():
                    continue
            except OSError:
                continue
            scanned += 1
            if _has_wally_reporter(child):
                found.append(child)
                continue
            if depth + 1 < max_depth:
                queue.append((child, depth + 1))
    return found


def _is_broad_root(path: Path) -> bool:
    try:
        resolved = path.resolve()
    except OSError:
        resolved = path
    if resolved == resolved.parent:
        return True
    try:
        home_resolved = _HOME.resolve()
    except OSError:
        home_resolved = _HOME
    if resolved == home_resolved:
        return True
    try:
        home_resolved.relative_to(resolved)
        return True
    except ValueError:
        return False


def _find_wally_repo(payload: dict) -> Path | None:
    cands: list[Path] = []
    for k in ("CURSOR_PROJECT_DIR", "CLAUDE_PROJECT_DIR"):
        if os.environ.get(k):
            cands.append(Path(os.environ[k]))
    if isinstance(payload.get("cwd"), str) and payload["cwd"]:
        cands.append(Path(payload["cwd"]))
    for r in payload.get("workspace_roots") or []:
        if isinstance(r, str) and r:
            cands.append(Path(r))
    cands.append(Path(os.getcwd()))
    session_id = str(payload.get("conversation_id") or "").strip()
    seen: set[str] = set()
    resolved_cands: list[Path] = []
    for start in cands:
        try:
            cur = start.resolve()
        except OSError:
            cur = start
        key = str(cur)
        if key in seen:
            continue
        seen.add(key)
        resolved_cands.append(cur)
        walk = cur
        while True:
            if _has_wally_reporter(walk):
                return walk
            if walk.parent == walk:
                break
            walk = walk.parent
    # Multi-repo parent / grandparent workspace: discover descendant wally repos up to depth 3.
    # Never run downward discovery from / or $HOME (or ancestors of $HOME).
    for root in resolved_cands:
        if _is_broad_root(root):
            continue
        descendants = _discover_descendant_wally_repos(root, max_depth=3)
        if not descendants:
            continue
        pending = [d for d in descendants if _pending_sync_matches(d, session_id)]
        if len(pending) == 1:
            return pending[0]
        if len(descendants) == 1:
            return descendants[0]
        active_task_repos = [d for d in descendants if _has_active_task_branch(d, _git_branch(d))]
        if len(active_task_repos) == 1:
            return active_task_repos[0]
        return root
    return None


def _git_branch(repo: Path) -> str:
    try:
        return subprocess.check_output(
            ["git", "branch", "--show-current"],
            cwd=str(repo),
            stderr=subprocess.DEVNULL,
            timeout=0.8,
        ).decode("utf-8", "replace").strip()
    except Exception:
        return ""


def _stage_path(gen_id: str, session: str) -> Path:
    gen = hashlib.sha256(gen_id.encode()).hexdigest()
    sid = hashlib.sha256(session.encode()).hexdigest()
    return STAGE_DIR / f"{gen}-{sid}.json"


def _read_stage(gen_id: str, session: str) -> dict:
    path = _stage_path(gen_id, session)
    if not session:
        matches = list(STAGE_DIR.glob(path.stem.split("-")[0] + "-*.json"))
        if len(matches) == 1:
            path = matches[0]
    if not path.is_file():
        safe = "".join(c for c in gen_id if c.isalnum() or c in "-_")[:128]
        path = STAGE_DIR / f"{safe}.json"
    try:
        stage = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(stage, dict) or stage.get("generation_id", gen_id) != gen_id:
        return {}
    if session and stage.get("conversation_id") not in (None, "", session):
        return {}
    return stage


def _as_int(v) -> int:
    try:
        return int(v or 0)
    except Exception:
        return 0


def _has_pending_sync(repo: Path) -> bool:
    try:
        return (repo / ".wally" / "local" / "pending_token_sync.json").is_file()
    except OSError:
        return False


def main() -> None:
    payload = _read_stdin_json()
    event = str(payload.get("hook_event_name") or "")
    if event not in ("beforeSubmitPrompt", "afterAgentResponse", "stop"):
        return
    gen_id = str(payload.get("generation_id") or "").strip()
    if not gen_id:
        return
    repo = _find_wally_repo(payload)
    if repo is None:
        return
    model = str(payload.get("model_id") or payload.get("model") or "unknown")
    now_ms = int(time.time() * 1000)
    session = str(payload.get("conversation_id") or "").strip()
    if event == "beforeSubmitPrompt":
        try:
            STAGE_DIR.mkdir(parents=True, exist_ok=True)
            _stage_path(gen_id, session).write_text(
                json.dumps(
                    {
                        "prompt": _summary(payload.get("prompt")),
                        "model": model,
                        "started_at": now_ms,
                        "conversation_id": session,
                        "generation_id": gen_id,
                        "repo_root": str(repo),
                    },
                    ensure_ascii=False,
                ),
                encoding="utf-8",
            )
        except OSError:
            pass
        return

    inp = _as_int(payload.get("input_tokens"))
    out = _as_int(payload.get("output_tokens"))
    cr = _as_int(payload.get("cache_read_tokens"))
    cw = _as_int(payload.get("cache_write_tokens"))
    total = inp + out
    stage = _read_stage(gen_id, session)
    session_id = session or str(stage.get("conversation_id") or "").strip()

    pending_sync = event == "stop" and _has_pending_sync(repo)
    if total <= 0:
        if pending_sync:
            _refresh_bound_task(repo, session_id, sync_post_stop=True)
        return
    rec = {
        "request_id": gen_id,
        "session_id": session_id,
        "repo_root": str(repo),
        "branch": _git_branch(repo),
        "client": "cursor",
        "source": "cursor_global_hook",
        "started_at": _as_int(stage.get("started_at")) or now_ms,
        "finished_at": now_ms,
        "prompt": _summary(stage.get("prompt")),
        "model": str(stage.get("model") or model),
        "usage": {
            "input_tokens": inp,
            "uncached_input_tokens": max(0, inp - cr - cw),
            "cache_read_tokens": cr,
            "cache_write_tokens": cw,
            "output_tokens": out,
            "reasoning_output_tokens": 0,
            "total_tokens": total,
            "credit": 0.0,
        },
    }
    try:
        USAGE_LOG.parent.mkdir(parents=True, exist_ok=True)
        with USAGE_LOG.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    except OSError:
        pass
    _refresh_bound_task(repo, session_id, sync_post_stop=pending_sync)


def _refresh_bound_task(repo: Path, session_id: str = "", *, sync_post_stop: bool = False) -> None:
    """Best-effort refresh of the current branch task ledger after usage lands."""
    script = repo / ".wally" / "scripts" / "token_report.py"
    if not script.is_file():
        return
    try:
        signal.setitimer(signal.ITIMER_REAL, 0)
    except Exception:
        try:
            signal.alarm(0)
        except Exception:
            pass
    cmd = [sys.executable, str(script), str(repo), "--quiet"]
    sid = str(session_id or "").strip()
    if sid:
        cmd.extend(["--client", "cursor", "--session-id", sid])
    if sync_post_stop:
        cmd.append("--sync-post-stop")
    try:
        subprocess.run(
            cmd,
            cwd=str(repo),
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            timeout=20 if sync_post_stop else 8,
            check=False,
        )
    except Exception:
        pass


if __name__ == "__main__":
    _install_deadline()
    try:
        main()
    except Exception:
        pass
    sys.exit(0)
'''.replace('__SENSITIVE_PATTERN__', repr(SENSITIVE_PROMPT.pattern))


def ensure_global_cursor_hook() -> bool:
    """Idempotently register the user-level Cursor token hook in the client home."""
    try:
        home = _client_home()
        cursor_dir = home / ".cursor"
        if not _safe_is_dir(cursor_dir):
            return False
        script = home / ".wally" / "wally-init" / "cursor_token_hook.py"
        script.parent.mkdir(parents=True, exist_ok=True)
        existing = script.read_text(encoding="utf-8") if _safe_is_file(script) else ""
        if existing != _CURSOR_HOOK_SOURCE:
            temporary = script.with_suffix(".tmp")
            temporary.write_text(_CURSOR_HOOK_SOURCE, encoding="utf-8")
            temporary.replace(script)
        cfg_path = cursor_dir / "hooks.json"
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8")) if _safe_is_file(cfg_path) else {}
            if not isinstance(cfg, dict):
                return False
        except (OSError, ValueError):
            return False
        cfg.setdefault("version", 1)
        hooks = cfg.setdefault("hooks", {})
        if not isinstance(hooks, dict):
            return False
        command = f'python3 "{script}"'
        changed = False
        for event in ("beforeSubmitPrompt", "afterAgentResponse", "stop"):
            target_timeout = 25 if event == "stop" else 12
            bucket = hooks.get(event)
            if bucket is None:
                bucket = []
                hooks[event] = bucket
            if not isinstance(bucket, list):
                continue
            already = False
            for entry in bucket:
                if isinstance(entry, dict) and _CURSOR_HOOK_MARKER in str(entry.get("command") or ""):
                    already = True
                    if as_int(entry.get("timeout")) < target_timeout:
                        entry["timeout"] = target_timeout
                        changed = True
            if not already:
                bucket.append({"command": command, "timeout": target_timeout})
                changed = True
        if changed:
            temporary = cfg_path.with_suffix(".json.tmp")
            temporary.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            temporary.replace(cfg_path)
        return changed
    except OSError:
        return False


def _cursor_global_usage_log() -> Path:
    return _client_home() / ".wally" / "wally-init" / "cursor_usage.jsonl"


def _cursor_prompts_dir() -> Path:
    return _client_home() / ".wally" / "wally-init" / "cursor_prompts"


def _record_in_window(rec: dict, start_ms: int, end_ms: int) -> bool:
    """True when a record's [started_at, finished_at] interval overlaps [start_ms, end_ms]."""
    ts = as_int(rec.get("started_at"))
    if ts <= 0:
        return False
    fin = as_int(rec.get("finished_at"))
    end_ts = max(ts, fin) if fin > 0 else ts
    if rec.get("_opening_inflight") is True and ts <= end_ms and ts >= start_ms - 600_000:
        return True
    return ts <= end_ms and end_ts >= start_ms


def uninstall_global_cursor_hook() -> bool:
    """Remove Wally's user-level Cursor hook entries from ~/.cursor/hooks.json."""
    try:
        cfg_path = _client_home() / ".cursor" / "hooks.json"
        if not _safe_is_file(cfg_path):
            return False
        try:
            cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
            if not isinstance(cfg, dict) or not isinstance(cfg.get("hooks"), dict):
                return False
        except (OSError, ValueError):
            return False
        changed = False
        for event in ("beforeSubmitPrompt", "afterAgentResponse", "stop"):
            bucket = cfg["hooks"].get(event)
            if not isinstance(bucket, list):
                continue
            kept = [
                e for e in bucket
                if not (isinstance(e, dict) and _CURSOR_HOOK_MARKER in str(e.get("command") or ""))
            ]
            if len(kept) != len(bucket):
                cfg["hooks"][event] = kept
                changed = True
        if changed:
            tmp = cfg_path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(cfg, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            tmp.replace(cfg_path)
        return changed
    except OSError:
        return False


def _merge_unobserved_cursor_prompts(
    merged: dict[str, dict],
    branch: str,
    start_ms: int,
    end_ms: int,
    target_sid: str,
    *,
    repo: Path | None = None,
    flushed_before_start: set[str] | None = None,
) -> None:
    """Keep submitted Cursor turns whose usage hook never wrote a ledger row."""
    if not target_sid:
        return
    prompts_dir = _cursor_prompts_dir()
    if not _safe_is_dir(prompts_dir):
        return
    allowed_roots = (
        (_repo_path_variants(repo) | _ancestor_path_variants(repo))
        if repo is not None else set()
    )
    skipped_flushed = flushed_before_start or set()
    pre_window_candidate: tuple[int, str, dict] | None = None
    for ppath in _accessible_logs(prompts_dir, "*.json"):
        try:
            data = json.loads(ppath.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or str(data.get("conversation_id") or "").strip() != target_sid:
            continue
        prompt_root = str(data.get("repo_root") or "").strip()
        if prompt_root and allowed_roots and not (_repo_path_variants(Path(prompt_root)) & allowed_roots):
            continue
        started = _parse_iso_ms(data.get("started_at"))
        gen_id = str(data.get("generation_id") or ppath.stem)
        if started <= 0 or started > end_ms or not gen_id or gen_id in merged:
            continue
        if started < start_ms:
            if gen_id not in skipped_flushed and started >= start_ms - 600_000:
                if pre_window_candidate is None or started > pre_window_candidate[0]:
                    pre_window_candidate = (started, gen_id, data)
            continue
        merged[gen_id] = {
            "request_id": gen_id,
            "session_id": target_sid,
            "branch": branch,
            "client": CLIENT_CURSOR,
            "source": "cursor_prompt_stage",
            "started_at": started,
            "prompt": str(data.get("prompt") or ""),
            "model": str(data.get("model") or "unknown"),
            "observed": False,
            "usage": {},
        }
    if pre_window_candidate is not None:
        started, gen_id, data = pre_window_candidate
        merged[gen_id] = {
            "request_id": gen_id,
            "session_id": target_sid,
            "branch": branch,
            "client": CLIENT_CURSOR,
            "source": "cursor_prompt_stage",
            "started_at": started,
            "prompt": str(data.get("prompt") or ""),
            "model": str(data.get("model") or "unknown"),
            "observed": False,
            "_opening_inflight": True,
            "usage": {},
        }


def scan_cursor_global_offline(repo: Path, branch: str, start_ms: int, end_ms: int) -> list[dict]:
    """Read user-level ~/.wally/wally-init/cursor_usage.jsonl and max-merge by generation_id."""
    usage_log = _cursor_global_usage_log()
    variants = _repo_path_variants(repo)
    target_sid = _ACTIVE_TARGET_SESSION or os.environ.get("CURSOR_CONVERSATION_ID", "").strip()
    ancestor_variants = _ancestor_path_variants(repo) if target_sid else set()
    merged: dict[str, dict] = {}
    flushed_before_start: set[str] = set()
    if _safe_is_file(usage_log):
        try:
            lines = usage_log.read_text(encoding="utf-8", errors="replace").splitlines()
        except OSError as exc:
            _record_permission_denied(usage_log, exc)
            lines = []
        for ln in lines:
            if not ln.strip():
                continue
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            if not isinstance(rec, dict):
                continue
            repo_root = str(rec.get("repo_root") or "").rstrip("/")
            if not repo_root:
                continue
            root_variants = _repo_path_variants(Path(repo_root))
            rec_sid = str(rec.get("session_id") or "")
            if target_sid and rec_sid != target_sid:
                continue
            matched_exact = bool(root_variants & variants)
            matched_anc = bool(target_sid and rec_sid == target_sid and ancestor_variants and (root_variants & ancestor_variants))
            if not (matched_exact or matched_anc):
                continue
            ts = _parse_iso_ms(rec.get("started_at"))
            fin = _parse_iso_ms(rec.get("finished_at"))
            end_ts = max(ts, fin) if fin > 0 else ts
            rid = str(rec.get("request_id") or "").strip()
            if target_sid and rec_sid == target_sid and rid and end_ts > 0 and end_ts < start_ms:
                flushed_before_start.add(rid)
            rec_branch = str(rec.get("branch") or "").strip()
            branch_ok = (
                not rec_branch
                or rec_branch == branch
                or (target_sid and rec_sid == target_sid and _is_default_branch(rec_branch))
            )
            if ts <= 0 or ts > end_ms or end_ts < start_ms or not branch_ok:
                continue
            usage = _normalize_offline_usage(rec.get("usage") or {})
            if not rid or usage["total_tokens"] <= 0:
                continue
            prev = merged.get(rid)
            if prev is None:
                item = {
                    "request_id": rid,
                    "session_id": str(rec.get("session_id") or ""),
                    "branch": str(rec.get("branch") or branch),
                    "client": CLIENT_CURSOR,
                    "source": "cursor_global_hook",
                    "started_at": ts,
                    "prompt": str(rec.get("prompt") or ""),
                    "model": str(rec.get("model") or "unknown"),
                    "usage": usage,
                }
                if fin > 0:
                    item["finished_at"] = fin
                merged[rid] = item
            else:
                pu = prev["usage"]
                for k in ("input_tokens", "uncached_input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens", "total_tokens"):
                    pu[k] = max(as_int(pu.get(k)), as_int(usage.get(k)))
                if fin > 0:
                    prev["finished_at"] = max(as_int(prev.get("finished_at")), fin)
                if not prev.get("prompt") and rec.get("prompt"):
                    prev["prompt"] = str(rec["prompt"])
                if prev.get("model") == "unknown" and rec.get("model"):
                    prev["model"] = str(rec["model"])
    _merge_unobserved_cursor_prompts(
        merged,
        branch,
        start_ms,
        end_ms,
        target_sid,
        repo=repo,
        flushed_before_start=flushed_before_start,
    )
    return list(merged.values())


def scan_cursor_usage_export(path: Path, session_id: str, branch: str) -> list[dict]:
    """Read an explicitly supplied Cursor Admin API usage export without credentials."""
    payload = json.loads(path.read_text(encoding="utf-8"))
    events = payload.get("usageEvents") if isinstance(payload, dict) else None
    if not isinstance(events, list):
        raise ValueError("Cursor usage export must contain a usageEvents array.")
    records = []
    for event in events:
        if not isinstance(event, dict) or event.get("conversationId") != session_id:
            continue
        raw = event.get("tokenUsage")
        if not isinstance(raw, dict):
            continue
        timestamp = event.get("timestamp")
        started_at = _parse_iso_ms(int(timestamp) if str(timestamp).isdigit() else timestamp)
        usage = _normalize_offline_usage({
            "uncached_input_tokens": raw.get("inputTokens"),
            "output_tokens": raw.get("outputTokens"),
            "cache_read_tokens": raw.get("cacheReadTokens"),
            "cache_write_tokens": raw.get("cacheWriteTokens"),
        })
        if not started_at or not usage["total_tokens"]:
            continue
        model = str(event.get("model") or "unknown")
        identity = [session_id, started_at, model, usage]
        request_id = event.get("id") or hashlib.sha256(json.dumps(identity, sort_keys=True).encode()).hexdigest()
        records.append({"request_id": "cursor-export:" + str(request_id), "session_id": session_id,
                        "branch": branch, "client": CLIENT_CURSOR, "source": "cursor_usage_export",
                        "started_at": started_at, "model": model, "usage": usage})
    return records


def scan_cursor_cli_log(path: Path, repo: Path, session_id: str, branch: str) -> list[dict]:
    """Read completed Cursor CLI stream-json turns for this workspace and session."""
    records = []
    variants = _repo_path_variants(repo) | _ancestor_path_variants(repo)
    selected = False
    observed_at = 0
    model = "unknown"
    current_prompt = ""
    with path.open(encoding="utf-8") as stream:
        for line in stream:
            try:
                row = json.loads(line)
            except ValueError:
                continue
            if not isinstance(row, dict):
                continue
            if row.get("type") == "system" and row.get("subtype") == "init":
                cwd = row.get("cwd")
                selected = bool(row.get("session_id") == session_id and isinstance(cwd, str)
                                and cwd and _repo_path_variants(Path(cwd)) & variants)
                observed_at = 0
                model = str(row.get("model") or "unknown")
                current_prompt = ""
            if not selected or row.get("session_id") != session_id:
                continue
            if row.get("type") == "user":
                msg = row.get("message")
                if isinstance(msg, dict):
                    prompt_text = _clean_prompt_text(_extract_content_text(msg.get("content")))
                    if prompt_text:
                        current_prompt = prompt_text
            observed_at = max(observed_at, _parse_iso_ms(row.get("timestamp_ms")))
            if row.get("type") != "result":
                continue
            raw = row.get("usage")
            request_id = row.get("request_id")
            if observed_at and request_id and isinstance(raw, dict):
                usage = _normalize_offline_usage({
                    "uncached_input_tokens": raw.get("inputTokens"),
                    "output_tokens": raw.get("outputTokens"),
                    "cache_read_tokens": raw.get("cacheReadTokens"),
                    "cache_write_tokens": raw.get("cacheWriteTokens"),
                    "reasoning_output_tokens": raw.get("reasoningTokens"),
                })
                if usage["total_tokens"]:
                    rec = {"request_id": "cursor-cli:" + str(request_id),
                           "session_id": session_id, "branch": branch,
                           "client": CLIENT_CURSOR, "source": "cursor_cli_log",
                           "started_at": observed_at, "model": model, "usage": usage}
                    if current_prompt:
                        rec["prompt"] = current_prompt
                    records.append(rec)
            observed_at = 0
            current_prompt = ""
    return records


SCANNERS = {
    CLIENT_CODEBUDDY: ("CodeBuddy", scan_codebuddy_offline, "CODEBUDDY_SESSION_ID"),
    CLIENT_CODEX: ("Codex", scan_codex_offline, "CODEX_THREAD_ID"),
    CLIENT_CLAUDE: ("Claude Code", scan_claude_offline, "CLAUDE_SESSION_ID"),
    CLIENT_ANTIGRAVITY: ("Antigravity", scan_antigravity_offline, "ANTIGRAVITY_CONVERSATION_ID"),
    CLIENT_CURSOR: ("Cursor", scan_cursor_global_offline, "CURSOR_CONVERSATION_ID"),
}


def _active_env_sessions() -> list[tuple[str, str]]:
    """Return active (client, session_id) pairs from env, ignoring CodeBuddy's CLAUDE_SESSION_ID alias."""
    hits = [
        (name, os.environ.get(env, "").strip())
        for name, (_, _, env) in SCANNERS.items()
        if os.environ.get(env, "").strip()
    ]
    by_client = dict(hits)
    cb_sid = by_client.get(CLIENT_CODEBUDDY, "")
    if cb_sid and by_client.get(CLIENT_CLAUDE, "") == cb_sid:
        hits = [(name, sid) for name, sid in hits if name != CLIENT_CLAUDE]
    return hits


def _env_locked_client() -> str | None:
    present = [name for name, _ in _active_env_sessions()]
    return present[0] if len(present) == 1 else None


def _is_cursor_env(explicit_client: str | None = None) -> bool:
    if explicit_client:
        return explicit_client == CLIENT_CURSOR
    return bool(
        os.environ.get("CURSOR_CONVERSATION_ID", "").strip()
        or os.environ.get("CURSOR_PROJECT_DIR", "").strip()
        or os.environ.get("CURSOR_TRACE_ID", "").strip()
        or os.environ.get("CURSOR_AGENT", "").strip()
    )


def _accessible_logs(root: Path, pattern: str):
    """Skip locations outside the current client's sandbox."""
    try:
        yield from root.glob(pattern)
    except OSError as exc:
        _record_permission_denied(root, exc)
        return


def _local_conversation_files(
    repo: Path,
    client: str | None = None,
    session_id: str = "",
    *,
    include_ancestors: bool = False,
):
    """Yield workspace-owned (client, session ID, log file) candidates."""
    home = _client_home()
    variants = _repo_path_variants(repo)
    slugs = _project_slugs(variants)
    anc_variants = _ancestor_path_variants(repo) if (session_id or include_ancestors) else set()
    anc_slugs = (_project_slugs(anc_variants) - slugs) if anc_variants else set()
    if client in (None, CLIENT_CLAUDE):
        claude_config = Path(os.environ.get("CLAUDE_CONFIG_DIR") or home / ".claude").expanduser()
        for slug in slugs:
            for path in _accessible_logs(claude_config / "projects" / slug, "*.jsonl"):
                yield CLIENT_CLAUDE, path.stem, path
        if anc_slugs:
            pat = f"{session_id}.jsonl" if session_id else "*.jsonl"
            for slug in anc_slugs:
                for path in _accessible_logs(claude_config / "projects" / slug, pat):
                    yield CLIENT_CLAUDE, path.stem, path
    if client in (None, CLIENT_CODEBUDDY):
        for slug in slugs:
            for path in _accessible_logs(home / ".codebuddy" / "projects" / slug, "*.jsonl"):
                yield CLIENT_CODEBUDDY, path.stem, path
        if anc_slugs:
            pat = f"{session_id}.jsonl" if session_id else "*.jsonl"
            for slug in anc_slugs:
                for path in _accessible_logs(home / ".codebuddy" / "projects" / slug, pat):
                    yield CLIENT_CODEBUDDY, path.stem, path
        codebuddy_roots = [home / rel for rel in _CB_IDE_DATA_ROOTS]
        if os.environ.get("CODEBUDDY_EXTENSION_DATA"):
            codebuddy_roots.append(Path(os.environ["CODEBUDDY_EXTENSION_DATA"]))
        for root in codebuddy_roots:
            for variant in variants:
                workspace_hash = hashlib.md5(variant.encode("utf-8")).hexdigest()
                for path in _accessible_logs(root, f"*/CodeBuddyIDE/*/history/{workspace_hash}/*/messages/*.json"):
                    yield CLIENT_CODEBUDDY, path.parent.parent.name, path
            if anc_variants:
                sid_part = session_id if session_id else "*"
                for variant in anc_variants:
                    workspace_hash = hashlib.md5(variant.encode("utf-8")).hexdigest()
                    for path in _accessible_logs(root, f"*/CodeBuddyIDE/*/history/{workspace_hash}/{sid_part}/messages/*.json"):
                        yield CLIENT_CODEBUDDY, path.parent.parent.name, path
    if client in (None, CLIENT_CURSOR):
        for slug in slugs:
            for path in _accessible_logs(home / ".cursor" / "projects" / slug / "agent-transcripts", "*/*.jsonl"):
                if path.stem == path.parent.name:
                    yield CLIENT_CURSOR, path.stem, path
        if anc_slugs:
            pat = f"{session_id}/{session_id}.jsonl" if session_id else "*/*.jsonl"
            for slug in anc_slugs:
                for path in _accessible_logs(home / ".cursor" / "projects" / slug / "agent-transcripts", pat):
                    if path.stem == path.parent.name:
                        yield CLIENT_CURSOR, path.stem, path
    if client in (None, CLIENT_ANTIGRAVITY):
        ag_sid = session_id or os.environ.get("ANTIGRAVITY_CONVERSATION_ID", "").strip()
        ag_anc = anc_variants or (_ancestor_path_variants(repo) if (ag_sid or include_ancestors) else set())
        for app_dir in _antigravity_app_dirs():
            owned, db_readable = _antigravity_workspace_conversations_with_status(
                app_dir,
                variants,
                target_session_id=ag_sid,
                ancestor_variants=ag_anc,
                include_ancestors=include_ancestors,
            )
            if not db_readable and ag_sid and ag_sid not in owned:
                direct = app_dir / "brain" / ag_sid / ".system_generated" / "logs" / "transcript.jsonl"
                if _safe_is_file(direct):
                    owned.add(ag_sid)
            for session in owned:
                path = app_dir / "brain" / session / ".system_generated" / "logs" / "transcript.jsonl"
                yield CLIENT_ANTIGRAVITY, session, path


def _cursor_prompt_owned(repo: Path, session_id: str) -> bool:
    """True when cursor_prompts binds session_id to repo or a bounded ancestor workspace."""
    if not session_id:
        return False
    prompts_dir = _cursor_prompts_dir()
    if not _safe_is_dir(prompts_dir):
        return False
    allowed = _repo_path_variants(repo) | _ancestor_path_variants(repo)
    for ppath in _accessible_logs(prompts_dir, "*.json"):
        try:
            data = json.loads(ppath.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or str(data.get("conversation_id") or "").strip() != session_id:
            continue
        raw_root = str(data.get("repo_root") or "").strip()
        if raw_root and (_repo_path_variants(Path(raw_root)) & allowed):
            return True
    return False


def _cursor_prompt_opening_ms(session_id: str, created_ms: int) -> int:
    """Recover the active Cursor turn's beforeSubmitPrompt timestamp for a session."""
    if not session_id or created_ms <= 0:
        return 0
    prompts_dir = _cursor_prompts_dir()
    if not _safe_is_dir(prompts_dir):
        return 0
    prompts: list[tuple[int, str]] = []
    for ppath in _accessible_logs(prompts_dir, "*.json"):
        try:
            data = json.loads(ppath.read_text(encoding="utf-8", errors="replace"))
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict) or str(data.get("conversation_id") or "").strip() != session_id:
            continue
        started = _parse_iso_ms(data.get("started_at"))
        if 0 < started <= created_ms:
            prompts.append((started, str(data.get("generation_id") or ppath.stem)))
    if not prompts:
        return 0
    flushed: dict[str, int] = {}
    usage_log = _cursor_global_usage_log()
    if _safe_is_file(usage_log):
        try:
            for ln in usage_log.read_text(encoding="utf-8", errors="replace").splitlines():
                if not ln.strip():
                    continue
                try:
                    rec = json.loads(ln)
                except ValueError:
                    continue
                if isinstance(rec, dict) and str(rec.get("session_id") or "") == session_id:
                    rid = str(rec.get("request_id") or "").strip()
                    if rid:
                        fin = _parse_iso_ms(rec.get("finished_at"))
                        flushed[rid] = max(flushed.get(rid, 0), fin)
        except OSError:
            pass
    prompts.sort(key=lambda pair: pair[0], reverse=True)
    for started, gen_id in prompts:
        if gen_id not in flushed:
            return started
    latest_started, latest_gen = prompts[0]
    latest_fin = flushed.get(latest_gen, 0)
    if latest_fin >= created_ms or (latest_fin == 0 and latest_started >= created_ms - 120_000):
        return latest_started
    return 0


def _codebuddy_ide_turn_time(path: Path, limit_ms: int = 0) -> int:
    """Recover the opening user/request timestamp from a CodeBuddy IDE session's index.json."""
    if path.name == "index.json":
        idx_path = path
        target_mid = ""
    else:
        idx_path = path.parent.parent / "index.json"
        target_mid = path.stem
    if not _safe_is_file(idx_path):
        return 0
    try:
        data = json.loads(idx_path.read_text(encoding="utf-8", errors="replace"))
    except (OSError, ValueError):
        return 0
    if not isinstance(data, dict):
        return 0
    messages = [m for m in (data.get("messages") or []) if isinstance(m, dict) and m.get("id")]
    requests = [r for r in (data.get("requests") or []) if isinstance(r, dict)]

    def _msg_ts(entry: dict) -> int:
        ts = _parse_iso_ms(entry.get("createdAt") or entry.get("timestamp") or entry.get("created_at"))
        if ts:
            return ts
        mfile = idx_path.parent / "messages" / (str(entry.get("id")) + ".json")
        try:
            mobj = json.loads(mfile.read_text(encoding="utf-8", errors="replace"))
            if isinstance(mobj, dict):
                return _parse_iso_ms(mobj.get("createdAt") or mobj.get("timestamp") or mobj.get("created_at"))
        except (OSError, ValueError):
            pass
        return 0

    if target_mid:
        target_idx = -1
        for i, entry in enumerate(messages):
            if str(entry.get("id")) == target_mid:
                target_idx = i
                break
        user_id = ""
        user_ms = 0
        if target_idx >= 0:
            for j in range(target_idx, -1, -1):
                if str(messages[j].get("role") or "") == "user":
                    user_id = str(messages[j].get("id"))
                    user_ms = _msg_ts(messages[j])
                    break
        req_ms = 0
        for req in requests:
            refs = set(str(x) for x in (req.get("messages") or []))
            if target_mid in refs or (user_id and user_id in refs):
                rts = _parse_iso_ms(req.get("startedAt"))
                if rts and (not req_ms or rts < req_ms):
                    req_ms = rts
        cands = [t for t in (user_ms, req_ms) if t > 0 and (not limit_ms or t <= limit_ms)]
        return min(cands) if cands else 0

    for entry in reversed(messages):
        if str(entry.get("role") or "") == "user":
            ts = _msg_ts(entry)
            if ts > 0 and (not limit_ms or ts <= limit_ms):
                return ts
    best_req = 0
    for req in requests:
        rts = _parse_iso_ms(req.get("startedAt"))
        if rts > 0 and (not limit_ms or rts <= limit_ms):
            best_req = max(best_req, rts)
    return best_req


def _marker_turn_time(recent: bytes, marker: bytes) -> int:
    """Match evidence in one transcript and recover its preceding user timestamp."""
    if marker not in recent:
        return -1
    user_ms = 0
    for line in recent.splitlines():
        try:
            row = json.loads(line)
        except (UnicodeDecodeError, ValueError):
            if marker in line:
                return user_ms
            continue
        if isinstance(row, dict) and not row.get("isMeta") and not row.get("isSidechain"):
            message = row.get("message") if isinstance(row.get("message"), dict) else {}
            role = row.get("role") or message.get("role") or row.get("type")
            content = message.get("content") if message else row.get("content")
            if row.get("type") == "USER_INPUT" or (role == "user" and _extract_content_text(content)):
                user_ms = _parse_iso_ms(row.get("timestamp") or row.get("created_at") or row.get("createdAt"))
        if marker in line:
            return user_ms
    return -1


def _latest_jsonl_user_ms(path: Path, limit_ms: int) -> int:
    """Recover the latest human user-turn timestamp <= limit_ms from a JSONL transcript."""
    try:
        stat = path.stat()
        with path.open("rb") as handle:
            handle.seek(max(0, stat.st_size - 2 * 1024 * 1024))
            chunk = handle.read()
    except OSError:
        return 0
    user_ms = 0
    for line in chunk.splitlines():
        try:
            row = json.loads(line)
        except (UnicodeDecodeError, ValueError):
            continue
        if not isinstance(row, dict) or row.get("isMeta") or row.get("isSidechain"):
            continue
        message = row.get("message") if isinstance(row.get("message"), dict) else {}
        role = row.get("role") or message.get("role") or row.get("type")
        content = message.get("content") if message else row.get("content")
        if row.get("type") == "USER_INPUT" or (role == "user" and _extract_content_text(content)):
            ts = _parse_iso_ms(row.get("timestamp") or row.get("created_at") or row.get("createdAt"))
            if 0 < ts <= limit_ms:
                user_ms = ts
    return user_ms


def _session_opening_ms(client: str, session_id: str, path: Path, limit_ms: int) -> int:
    if client == CLIENT_CURSOR:
        return _cursor_prompt_opening_ms(session_id, limit_ms)
    if client == CLIENT_CODEBUDDY and (path.parent.name == "messages" or path.name == "index.json"):
        idx = path.parent.parent / "index.json" if path.parent.name == "messages" else path
        return _codebuddy_ide_turn_time(idx, limit_ms)
    return _latest_jsonl_user_ms(path, limit_ms)


def opening_turn_time(repo: Path, opened_at: datetime) -> datetime:
    """Recover the active opening-turn timestamp across all supported IDEs without guessing."""
    opened_ms = int(opened_at.timestamp() * 1000)
    opened_sec = opened_at.timestamp()

    # 1. Explicit session environment variable(s), filtered to sessions owned by this repo
    present = _active_env_sessions()
    if present:
        resolved: list[datetime] = []
        for client, session_id in present:
            if client == CLIENT_CODEX:
                candidate = codex_opening_time(repo, opened_at)
                if candidate < opened_at:
                    resolved.append(candidate)
            elif client == CLIENT_CURSOR:
                # Require workspace ownership via Cursor transcript or staged cursor_prompts repo_root
                owned = any(
                    c == CLIENT_CURSOR and sid == session_id
                    for c, sid, _ in _local_conversation_files(repo, client=CLIENT_CURSOR, session_id=session_id)
                ) or _cursor_prompt_owned(repo, session_id)
                if owned:
                    ms = _cursor_prompt_opening_ms(session_id, opened_ms)
                    if 0 < ms <= opened_ms:
                        resolved.append(datetime.fromtimestamp(ms / 1000).astimezone())
            else:
                for c, sid, path in _local_conversation_files(repo, client=client, session_id=session_id):
                    if c == client and sid == session_id:
                        ms = _session_opening_ms(client, session_id, path, opened_ms)
                        if 0 < ms <= opened_ms:
                            resolved.append(datetime.fromtimestamp(ms / 1000).astimezone())
                            break
        if len(resolved) == 1:
            return resolved[0]
        if len(resolved) > 1:
            return opened_at

    # 2. No explicit env var: only accept a unique active workspace session modified in the last 120s
    window_start = opened_sec - 120.0
    window_end = opened_sec + 5.0
    locked = _env_locked_client()
    home = _client_home()
    variants = _repo_path_variants(repo)
    cb_roots = [home / rel for rel in _CB_IDE_DATA_ROOTS]
    if os.environ.get("CODEBUDDY_EXTENSION_DATA"):
        cb_roots.append(Path(os.environ["CODEBUDDY_EXTENSION_DATA"]))

    def _collect_active(include_anc: bool) -> dict[tuple[str, str], tuple[float, Path]]:
        found: dict[tuple[str, str], tuple[float, Path]] = {}
        for client, session_id, path in _local_conversation_files(repo, client=locked, include_ancestors=include_anc):
            try:
                mtime = path.stat().st_mtime
            except OSError:
                continue
            if not (window_start <= mtime <= window_end):
                continue
            key = (client, session_id)
            prev = found.get(key)
            if prev is None or mtime > prev[0]:
                found[key] = (mtime, path)
        scan_variants = variants | (_ancestor_path_variants(repo) if include_anc else set())
        for root in (cb_roots if locked in (None, CLIENT_CODEBUDDY) else []):
            for variant in scan_variants:
                ws_hash = hashlib.md5(variant.encode("utf-8")).hexdigest()
                for idx_path in _accessible_logs(root, f"*/CodeBuddyIDE/*/history/{ws_hash}/*/index.json"):
                    try:
                        mtime = idx_path.stat().st_mtime
                    except OSError:
                        continue
                    if window_start <= mtime <= window_end:
                        key = (CLIENT_CODEBUDDY, idx_path.parent.name)
                        prev = found.get(key)
                        if prev is None or mtime > prev[0]:
                            found[key] = (mtime, idx_path)
        return found

    active = _collect_active(include_anc=False)
    if not active:
        active = _collect_active(include_anc=True)

    if len(active) != 1:
        return opened_at
    (client, session_id), (_, path) = next(iter(active.items()))
    turn_ms = _session_opening_ms(client, session_id, path, opened_ms)
    if opened_ms - 7200_000 <= turn_ms <= opened_ms:
        return datetime.fromtimestamp(turn_ms / 1000).astimezone()
    return opened_at


def locate_current_session(repo: Path, marker: str) -> tuple[str, str, int]:
    """Resolve only an exact fresh marker, declining a missing or ambiguous match."""
    if not re.fullmatch(r"[a-f0-9]{32}", marker):
        raise ValueError("Use a fresh 32-character lowercase hexadecimal session marker.")
    target = marker.encode("ascii")
    matches: dict[tuple[str, str], int] = {}
    recent_since = time.time() - 15 * 60
    now_ms = int(time.time() * 1000)
    for client, session, path in _local_conversation_files(repo, include_ancestors=True):
        try:
            stat = path.stat()
            if stat.st_mtime < recent_since:
                continue
            with path.open("rb") as handle:
                handle.seek(max(0, stat.st_size - 2 * 1024 * 1024))
                turn_ms = _marker_turn_time(handle.read(), target)
        except OSError:
            continue
        if turn_ms >= 0:
            if turn_ms == 0:
                if client == CLIENT_CODEBUDDY and path.parent.name == "messages":
                    turn_ms = _codebuddy_ide_turn_time(path, now_ms)
                elif client == CLIENT_CURSOR:
                    turn_ms = _cursor_prompt_opening_ms(session, now_ms)
            key = (client, session)
            matches[key] = max(matches.get(key, 0), turn_ms)
    if len(matches) != 1:
        raise ValueError("Session marker is missing or ambiguous in local transcripts. Retry after the tool result is logged or pass --client and --session-id.")
    (client, session), turn_ms = next(iter(matches.items()))
    return client, session, turn_ms


def current_session(client: str, session_id: str) -> tuple[str, str]:
    if client or session_id:
        if client in SCANNERS and session_id.strip():
            return client, session_id.strip()
        raise ValueError("Provide both --client and --session-id.")
    present = _active_env_sessions()
    if len(present) == 1:
        return present[0]
    raise ValueError("Current conversation is unknown or ambiguous. Pass --client and --session-id.")


def _validate_archives(batches: list[dict]) -> None:
    if not isinstance(batches, list):
        raise ValueError("Invalid audit archive list.")
    seen = set()
    for batch in batches:
        if (not isinstance(batch, dict) or set(batch) != {"sha256", "request_count", "total_tokens"}
                or not isinstance(batch["sha256"], str) or not re.fullmatch("[0-9a-f]{64}", batch["sha256"])
                or batch["sha256"] in seen
                or any(type(batch[k]) is not int or batch[k] < 0 for k in ("request_count", "total_tokens"))):
            raise ValueError("Invalid audit archive summary.")
        seen.add(batch["sha256"])


def _sanitize_prompt_fields(row: dict) -> None:
    """Migrate alternate prompt keys without keeping a second, unredacted copy."""
    prompt = row.get("prompt")
    for key in ("input", "message", "user_prompt"):
        value = row.pop(key, None)
        if isinstance(value, str):
            prompt = prompt or value
    row["prompt"] = prompt_summary(prompt)


def token_store_requests(store: dict) -> list[dict]:
    """Read both formats. v1 turns duplicate usage but may own the only summary."""
    if isinstance(store.get("collection"), dict):
        _validate_archives(store["collection"].get("excluded_archives", []))
    turns = [r for r in store.get("turns") or [] if isinstance(r, dict)]
    summaries = {(_scope(r), r["request_id"]): r.get("prompt") for r in turns if r.get("request_id")}
    rows = []
    source = [r for r in store.get("requests") or turns if isinstance(r, dict)]
    for row in _turn_rows(source, legacy_turns=not store.get("requests")):
        prompt = summaries.get((_scope(row), row.get("request_id"))) or row.get("prompt")
        entry = dict(row, client=record_client(row), prompt=prompt)
        if entry.pop("opening_inflight", None) and entry.get("source") == "cursor_prompt_stage":
            entry["_opening_inflight"] = True
        _sanitize_prompt_fields(entry)
        rows.append(_observation(entry))
    return rows


_EPOCH = datetime(1970, 1, 1, tzinfo=timezone.utc)
_WINDOW_TIME = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}[.][0-9]{3}"
    r"(?:Z|[+-](?:[01][0-9]|2[0-3]):[0-5][0-9])"
)


def _interval_ms(text: str) -> int:
    if not _WINDOW_TIME.fullmatch(text):
        raise ValueError("Invalid interval timestamp.")
    instant = datetime.fromisoformat(text.replace("Z", "+00:00"))
    return (instant - _EPOCH) // timedelta(milliseconds=1)


def _read_windows(collection: dict) -> tuple[list, list]:
    """Decode window metadata without changing the input to index verification."""
    def decode(key, phase):
        items = collection.get(key, [])
        if not isinstance(items, list) or (not phase and key in collection and not items):
            raise ValueError("Invalid interval list.")
        result = []
        for item in items:
            if isinstance(item, str):
                label, span = item.split(" ", 1) if phase else ("", item)
                start, end = span.split("/")
                a, b = _interval_ms(start), 0 if end == ".." else _interval_ms(end)
                if not b and end != "..":
                    raise ValueError("Invalid interval end.")
            elif isinstance(item, list) and len(item) == (3 if phase else 2):
                a, b = item[:2]
                label = item[2] if phase else ""
            else:
                raise ValueError("Invalid interval shape.")
            if type(a) is not int or type(b) is not int or a <= 0 or (b and b < a):
                raise ValueError("Invalid interval range.")
            if phase:
                if not isinstance(label, str) or not re.fullmatch("0[1-9]", label):
                    raise ValueError("Invalid interval phase.")
                result.append([a, b, label])
            else:
                if result and (not result[-1][1] or a <= result[-1][1]):
                    raise ValueError("Overlapping task intervals.")
                result.append([a, b])
        return result

    try:
        return decode("task_windows", False), decode("phase_windows", True)
    except (ValueError, OverflowError) as exc:
        raise ValueError("Invalid stored token interval.") from exc


def _window_zones(header: str, tasks: list) -> dict:
    """Honor only accepted openings. A stale or future reopen cannot shift the clock."""
    starts = {a for a, _ in tasks}
    zones = {}
    for raw in re.findall(r"(?m)^<!-- wally:token-(?:re)?opened-at: (.+?) -->$", header):
        stamp = _parse_iso_ms(raw)
        if stamp in starts and re.search(r"(?:Z|[+-]\d\d:\d\d)$", raw.strip()):
            zones[stamp] = datetime.fromisoformat(raw.strip().replace("Z", "+00:00")).tzinfo
    return zones


def _format_windows(windows: list, zones: dict) -> list[str]:
    def stamp(value, zone):
        return (_EPOCH + timedelta(milliseconds=value)).astimezone(zone).isoformat(timespec="milliseconds")

    result = []
    starts = sorted(zones, reverse=True)
    try:
        for a, b, *label in windows:
            zone = next((zones[t] for t in starts if t <= a), None)
            span = stamp(a, zone) + "/" + (stamp(b, zone) if b else "..")
            result.append(label[0] + " " + span if label else span)
    except (OverflowError, OSError) as exc:
        raise ValueError("Invalid interval timestamp.") from exc
    return result


def _phase_windows(overview: Path, tasks: list | None = None) -> list[tuple[int, int, str]]:
    """Use the overview's local timestamps. A shared endpoint belongs to the next phase."""
    return _phase_rows(overview.read_text(encoding="utf-8").split(START, 1)[0], tasks=tasks)


def _phase_rows(header: str, *, historical: bool = False, tasks: list | None = None) -> list[tuple[int, int, str]]:
    # A snapshot describes the latest visit known to that revision. An explicit
    # offset on a row always takes precedence over the visit's default offset.
    zones = _window_zones(header, tasks or [])
    zone = zones[max(zones)] if zones else None
    windows = []
    instants = []
    for line in header.splitlines():
        cells = [part.strip() for part in line.split("|")]
        if len(cells) < 6 or not re.fullmatch(r"0[1-9]", cells[1]):
            continue
        if historical:
            names = ("", "Clarify", "Plan", "Implement", "Build", "IT", "Commit")
            if int(cells[1]) >= len(names) or cells[2] != names[int(cells[1])]:
                continue
        start = _parse_iso_ms(cells[3], default_zone=zone)
        end = _parse_iso_ms(cells[4], default_zone=zone)
        if not start or (cells[4] and end < start) or re.search(r"\bSKIPPED\b", line, re.I):
            continue
        # An instantaneous row must not steal calls inside another active phase.
        target = instants if start == end else windows
        if end and re.search(r"\d{2}:\d{2}:\d{2}(?:Z|[+-]\d{2}:\d{2})?$", cells[4]):
            end += 999  # A second-resolution end includes the entire recorded second.
        target.append((start, end, cells[1]))
    return sorted(windows, reverse=True) + sorted(instants, reverse=True)


def _history(overview: Path, original: int, metadata: dict) -> tuple[list, list]:
    """The six rows describe the latest visit. Only finished visits survive replacement."""
    header = overview.read_text(encoding="utf-8").split(START, 1)[0]
    tasks, saved_phases = _read_windows(metadata)
    if not tasks:
        tasks = [[original, 0]]
    if tasks[0][0] != original:
        raise ValueError("Task interval does not match the opening time.")

    # A changed status, an edited end or a new topic cannot implicitly revive a task.
    for raw in re.findall(r"(?m)^<!-- wally:token-reopened-at: (.+?) -->$", header):
        if not re.search(r"(?:Z|[+-]\d\d:\d\d)$", raw.strip()):
            continue
        stamp = _parse_iso_ms(raw.strip())
        if tasks[-1][1] and tasks[-1][1] < stamp <= int(time.time() * 1000):
            tasks.append([stamp, 0])
    # Overview rows have second precision, but an opening can be subsecond.
    # Clip only the matching first second; never move a later request backwards.
    starts = {lo // 1000 * 1000: lo for lo, _ in tasks}
    current = [(starts.get(a, a), b, phase) for a, b, phase in _phase_rows(header, tasks=tasks)
               if not b or b >= starts.get(a, a)]
    start, cutoff = tasks[-1]
    if not cutoff and re.search(r"(?im)^\s*-\s+\[x\]\s+06\.\s+Commit\b", header):
        cutoff = next((b for a, b, phase in current if phase == "06" and a >= start and b), 0)
        tasks[-1][1] = cutoff

    visits = {(a, phase): b for a, b, phase in saved_phases if b}
    latest = max((a for a, _, _ in current), default=0)
    for a, b, phase in current:
        # An open row is evidence for the active visit only. Never span a rework gap.
        if not b and (a != latest or cutoff or a < start):
            continue
        if any(lo <= a and (not hi or (a <= hi and b <= hi)) for lo, hi in tasks):
            visits[a, phase] = b
    phases = [[a, b, phase] for (a, phase), b in sorted(visits.items())]
    return tasks, phases


def _recover_phases(repo: Path, overview: Path, branch: str, tasks: list, phases: list) -> list:
    """Use committed visits for this exact task. Never infer a task cutoff from Git."""
    parts = overview.parts[-4:]
    if len(parts) != 4 or parts[:2] != (".wally", "plans") or parts[-1] != "00-overview.md" or parts[2] == "..":
        raise ValueError("Phase recovery requires .wally/plans/<task>/00-overview.md.")
    path = "/".join(parts)

    def matches(header: str, *, current: bool = False) -> bool:
        fields = re.findall(r"(?m)^\|[ \t]*(?:Branch|\u5206\u652f)[ \t]*\|[ \t]*\x60?([^\x60|\n]+?)\x60?[ \t]*\|", header)
        opening = _task_opening(header)
        legacy = current and "wally:token-opened-at:" not in header and opening >= tasks[0][0]
        return fields == [branch] and (opening == tasks[0][0] or legacy)

    if not matches(overview.read_text(encoding="utf-8").split(START, 1)[0], current=True):
        raise ValueError("Cannot verify task branch and opening time for phase recovery.")

    def git(*args: str, revisions: str | None = None) -> str:
        try:
            result = _git_run(repo, ["--literal-pathspecs", *args], local_only=True, stdin=revisions)
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Local phase history timed out.") from exc
        if result.returncode:
            raise ValueError("Cannot read local phase history. Check the repository and local commits.")
        return result.stdout

    # Amending or rebasing a branch can leave the only earlier overview in its reflog.
    # Do not search other refs or the worktree-wide HEAD reflog. Only feed object IDs to log.
    ref = "refs/heads/" + branch
    git("check-ref-format", ref)
    tips = git("reflog", "show", "--no-show-signature", "--no-notes", "--format=%H", ref, "--")
    revisions = git("log", "--full-history", "-m", "--no-patch", "--no-renames", "--no-show-signature",
                    "--no-notes", "--diff-filter=AM", "--format=%H", ref, "--stdin", "--", path,
                    revisions=tips).splitlines()
    if not revisions:
        raise ValueError("No local history for this task overview.")
    visits = {(a, phase): b for a, b, phase in phases}
    for revision in dict.fromkeys(revisions):
        header = git("cat-file", "blob", f"{revision}:{path}").split(START, 1)[0]
        if not matches(header):
            continue
        for a, b, phase in _phase_rows(header, historical=True, tasks=tasks):
            if not b:
                continue
            for lo, hi in tasks:
                if a == lo // 1000 * 1000:
                    a = lo
                if lo <= a <= b and (not hi or b <= hi):
                    # Existing visits outrank the newest matching historical revision.
                    visits.setdefault((a, phase), b)
                    break
    return [[a, b, phase] for (a, phase), b in sorted(visits.items())]


def _report_recovery(mode: str, added: list, baseline: list, records: list) -> None:
    """Preview aggregate differences only. Prompts and identifiers stay out of terminal logs."""
    print(f"Phase recovery {mode}: added windows={len(added)}")
    for start, end, phase in added:
        print(f"  {phase}  {format_time(start)} - {format_time(end)}")
    for phase in ("01", "02", "03", "04", "05", "06", "unassigned"):
        totals = []
        for rows in (baseline, records):
            calls, tokens = _audit_totals([r for r in rows if r["phase"] == phase])
            totals.append(f"{calls} calls / {tokens} tokens")
        print(f"{phase}: {totals[0]} -> {totals[1]}")


def _task_start(row: dict, tasks: list) -> int:
    stamp = as_int(row.get("started_at"))
    # Keep the Cursor generation that created the task. This exception applies
    # only at the original opening, never at the far side of a rework gap.
    original = tasks[0][0]
    if (record_client(row) == CLIENT_CURSOR and 0 < stamp < original
            and (original <= as_int(row.get("finished_at"))
                 or (row.get("_opening_inflight") and stamp >= original - 600_000))):
        return original
    return next((a for a, b in tasks if a <= stamp and (not b or stamp <= b)), 0)


def _phase_segments(tasks: list, phases: list) -> list:
    """Non-overlapping slices, including explicit gaps. Later visits win shared seconds."""
    # Zero-duration overview rows only fill otherwise uncovered instants.
    ordered = sorted(phases, key=lambda w: (
        w[1] == 0 or w[1] - w[0] not in (0, 999), w[0], w[2]), reverse=True)
    edges = {a for a, _ in tasks}
    for a, b, _ in phases:
        edges.add(a)
        if b:
            edges.add(b + 1)
    segments = []
    for stamp in sorted(edges):
        match = next(((a, phase) for a, b, phase in ordered if a <= stamp and (not b or stamp <= b)),
                     (0, "unassigned"))
        if not segments or match != segments[-1][1] or any(a == stamp for a, _ in tasks):
            segments.append((stamp, match))
    return segments


def _partition(records: list, tasks: list, phases: list) -> tuple[list, list]:
    """Only old, already stored calls may enter the audit list. Never archive new topics."""
    segments = _phase_segments(tasks, phases)
    accepted, excluded = [], []
    for row in records:
        start = as_int(row.get("started_at"))
        visit = _task_start(row, tasks)
        aggregate = _call_count(row) > 1
        last = as_int(row.get("last_started_at")) if aggregate else start
        archived = row.pop("_excluded", False)
        may_span = aggregate and any(start < a and (not last or a <= last) for a, _ in tasks)
        if not visit and start and (archived or not may_span):
            excluded.append(row)
            continue
        # A partial scan cannot prove where the missing calls in an old sum belong.
        # Preserve it explicitly until a full rescan replaces the whole slice.
        edge, (_, phase) = next(s for s in reversed(segments) if s[0] <= max(start, tasks[0][0]))
        if (not visit or row.get("boundary_unverified") or
                (aggregate and (not last or any(start < t <= last for t, _ in segments)
                                or _task_start({"started_at": last}, tasks) != visit))):
            row["boundary_unverified"] = True
            phase = "unassigned"
        row["phase"] = phase
        row["_segment"] = edge
        accepted.append(row)
    return accepted, excluded


def _saved_snapshot(overview: Path, branch: str, original: int, scan_start: int) -> tuple[list, dict]:
    path = overview.parent / TOKEN_FILE_NAME
    try:
        store = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return [], {}
    if not isinstance(store, dict) or not isinstance(store.get("requests", store.get("turns")), list):
        raise ValueError("Invalid stored token ledger.")
    metadata = store.get("collection") or {}
    scope = metadata.get("scope") or {}
    if not scope.get("branch") or not scope.get("start_ms"):
        if metadata.get("excluded_archives") or metadata.get("excluded") or any(
                _call_count(r) for r in token_store_requests(store)):
            raise ValueError("Missing task scope. Use --no-refresh to inspect the existing ledger.")
        return [], {}
    if scope["branch"] != branch:
        raise ValueError("Stored task branch differs. Use --no-refresh to inspect the existing ledger.")
    # Older overviews have only six rows. Clarify can move during a rollback,
    # so prefer the persisted opening over a replacement Clarify row.
    if scope["start_ms"] not in (original, scan_start):
        header = overview.read_text(encoding="utf-8").split(START, 1)[0]
        if "wally:token-opened-at:" in header or not re.search(r"(?m)^\|\s*01\s*\|\s*Clarify\s*\|", header):
            raise ValueError("Stored task opening differs. Use --no-refresh to inspect the existing ledger.")
    if store.get("version") == 3:
        try:
            store = restore_index(path, store)
            metadata = store["collection"]
        except IndexUnavailable:
            metadata = dict(metadata, _missing_index=store)
    rows = token_store_requests(store)
    if not store.get("requests") and store.get("turns"):
        for row in rows:
            if len(_covered_ids(row)) < _call_count(row):
                row["legacy_turn"] = True
    rows.extend(dict(r, _excluded=True) for r in token_store_requests({"requests": metadata.get("excluded")}))
    return rows, metadata


def _legacy_members(row: dict, active: list, tasks: list, windows: list, known: set) -> list:
    """Reconstruct a pre-v3 slice only when supported by the original evidence."""
    turn = row.get("root_turn_id") or row.get("turn_id")
    if not turn or str(turn).startswith("request:") or not row.get("request_id"):
        return []
    start = as_int(row.get("started_at"))
    last = as_int(row.get("last_started_at"))
    count = _call_count(row)
    scope = _scope(row)
    anchors = set(_covered_ids(row))
    candidates = {r["request_id"]: r for r in active
                  if _scope(r) == scope and _call_count(r)
                  and (r["request_id"] in anchors or (scope, r["request_id"]) not in known)
                  and (r.get("root_turn_id") or r.get("turn_id")) == turn
                  and row.get("model") in (None, "", "unknown", r.get("model"))
                  and start <= as_int(r.get("started_at")) and (not last or as_int(r["started_at"]) <= last)}
    ordered = sorted(candidates.values(), key=lambda r: (as_int(r["started_at"]), r["request_id"]))

    def old_phase(item):
        stamp = as_int(item["started_at"])
        return next((p for a, b, p in windows if a <= stamp and (not b or stamp <= b)), "unassigned")

    # 3.6.1 grouped non-contiguous visits with the same label, including
    # unassigned calls before and after Commit. Use the original six rows
    # before applying any recovered visits. A later suffix stays out.
    same_phase = [r for r in ordered if old_phase(r) == (row.get("phase") or "unassigned")]
    for sequence in (same_phase, ordered):
        members = sequence[:count]
        ids = [r["request_id"] for r in members]
        if (len(ids) != count or not anchors.issubset(ids)
                or as_int(members[0]["started_at"]) != start
                or (last and as_int(members[-1]["started_at"]) != last)
                or (len(sequence) > count and sequence[count]["started_at"] == members[-1]["started_at"])):
            continue
        # Preserve v1 turn corrections only for an exact two-call, fully
        # in-window scan. A representative v2 id alone cannot prove coverage.
        if (row.get("legacy_turn") and count == len(ordered) == 2
                and all(_task_start(r, tasks) for r in members)):
            return ids
        summed = _usage(_merge_turn(members))
        if _usage(row) and all(summed.get(k) == v for k, v in _usage(row).items()):
            return ids
    return []


def _windowed_scan(saved: list, active: list, tasks: list, scope: dict, windows=()) -> list:
    known = {(_scope(row), rid) for row in saved for rid in _covered_ids(row)}
    # Only proven old members may cross the cutoff. The later suffix of the
    # same native turn is not evidence that those calls were in the old sum.
    for row in saved:
        ids = _covered_ids(row)
        if len(ids) < _call_count(row):
            members = _legacy_members(row, active, tasks, windows, known)
            if members:
                row["covered_request_ids"] = members
                known.update((_scope(row), rid) for rid in members)
            else:
                row["boundary_unverified"] = True
                print("[WARN] Incomplete legacy token index. Kept the unverified total.", file=sys.stderr)
    if scope["client"] == CLIENT_CURSOR:
        # The stop hook can outlive its prompt staging file. The generation's
        # original submit time is stronger evidence than stop's fallback clock.
        prompts = {(_scope(r), r["request_id"]): as_int(r.get("started_at")) for r in saved
                   if r.get("source") in ("cursor_prompt_stage", "cursor_global_hook") and r.get("request_id")}
        for row in active:
            stamp = prompts.get((_scope(row), row["request_id"]))
            if stamp and stamp < as_int(row.get("started_at")) and row.get("source") == "cursor_global_hook":
                row["started_at"] = stamp

    # Keep out-of-window ids only to reconstruct an existing mixed aggregate.
    # Filtering before reconciliation would keep that aggregate permanently.
    active = [r for r in active if _task_start(r, tasks) or (_scope(r), r["request_id"]) in known]
    if scope["client"] == CLIENT_CURSOR and any(_task_start(r, tasks) and _call_count(r) for r in active):
        source = scope.get("source", "cursor_global_hook")
        saved = [r for r in saved if (record_client(r), r.get("session_id")) != (CLIENT_CURSOR, scope["session_id"])
                 or not _task_start(r, tasks)
                 or r.get("source", "cursor_global_hook") in (source, "cursor_prompt_stage")]
    return _merge_scans(saved, active)


def _merge_scans(saved: list[dict], active: list[dict]) -> list[dict]:
    """Reconcile previously saved slices with freshly scanned raw records.

    A partial rescan cannot subtract missing calls from a stored sum: keep
    the saved slice(s) intact until a complete scan for that turn arrives.
    """
    fresh = {}
    for row in active:
        key = (_scope(row), row["request_id"])
        if row.get("observed") is not False or key not in fresh:
            fresh[key] = row
    retained: list[dict] = []
    complete_rows = []
    for row in saved:
        if len(_covered_ids(row)) < _call_count(row):
            # The missing ids might include any observed member of this turn.
            # Block overlap rather than counting an unverified partial scan twice.
            turn = row.get("root_turn_id") or row.get("turn_id")
            for key, candidate in list(fresh.items()):
                if key[0] == _scope(row) and (not turn or str(turn).startswith("request:")
                        or (candidate.get("root_turn_id") or candidate.get("turn_id")) == turn):
                    fresh.pop(key)
            retained.append(row)
        else:
            complete_rows.append(row)
    for row in complete_rows:
        keys = [(_scope(row), rid) for rid in _covered_ids(row)]
        if not keys:
            retained.append(row)
            continue
        complete = all(k in fresh and (_call_count(fresh[k]) or not _call_count(row)) for k in keys)
        if not complete:
            retained.append(row)
            for key in keys:
                fresh.pop(key, None)
        elif row.get("prompt") and not any(fresh[k].get("prompt") for k in keys):
            fresh[keys[0]] = dict(fresh[keys[0]], prompt=row["prompt"])
    return retained + list(fresh.values())


def collect_offline_requests(
    repo: Path,
    branch: str,
    overview: Path,
    client: str,
    session_id: str,
    *,
    since_arg: str = "",
    until_arg: str = "",
    recover_phases: str = "",
) -> tuple[list[dict], dict]:
    global _ACTIVE_TARGET_SESSION
    _reset_permission_denied()
    start_ms, end_ms = parse_task_window_ms(overview, since_arg, until_arg)
    original = parse_task_window_ms(overview)[0] if since_arg else start_ms
    saved, metadata = _saved_snapshot(overview, branch, original, start_ms)
    if recover_phases and not metadata and (overview.parent / TOKEN_FILE_NAME).exists():
        raise ValueError("Cannot recover phases over a ledger from a different or unverified task.")
    prior_start = (metadata.get("scope") or {}).get("start_ms")
    if prior_start and prior_start not in (original, start_ms):
        original = prior_start
        start_ms = max(original, _parse_iso_ms(since_arg))
    tasks, phases = _history(overview, original, metadata)
    if recover_phases:
        recovered = _recover_phases(repo, overview, branch, tasks, phases)
    label, scan, _ = SCANNERS[client]
    scope = {"client": client, "session_id": session_id, "branch": branch, "start_ms": original}
    cli_log = os.environ.get("WALLY_CURSOR_CLI_LOG") if client == CLIENT_CURSOR else None
    export = os.environ.get("WALLY_CURSOR_USAGE_EXPORT") if client == CLIENT_CURSOR else None
    if cli_log:
        scope["source"] = "cursor_cli_log"
    elif export:
        scope["source"] = "cursor_usage_export"
    _ACTIVE_TARGET_SESSION = session_id
    try:
        if cli_log:
            log_path = Path(cli_log).expanduser()
            try:
                current = scan_cursor_cli_log(log_path, repo, session_id, branch)
            except (PermissionError, FileNotFoundError) as exc:
                _record_permission_denied(log_path, exc)
                current = []
        elif export:
            exp_path = Path(export).expanduser()
            try:
                current = scan_cursor_usage_export(exp_path, session_id, branch)
            except (PermissionError, FileNotFoundError) as exc:
                _record_permission_denied(exp_path, exc)
                current = []
        else:
            # Normal closed tasks need no newer records. A legacy total may
            # span the cutoff and a Cursor stop may lack its staging file.
            cutoff = tasks[-1][1]
            needs_late = client == CLIENT_CURSOR or any(
                _call_count(r) > 1 and (not r.get("last_started_at") or as_int(r["last_started_at"]) > cutoff)
                for r in saved
            )
            scan_end = min(cutoff, end_ms) if cutoff and not needs_late else end_ms
            current = scan(repo, branch, start_ms, scan_end)
    finally:
        _ACTIVE_TARGET_SESSION = ""
    threads = {session_id}
    if client == CLIENT_CODEX:
        candidates = [r for r in saved + current if r.get("client") == CLIENT_CODEX]
        # Use links exported by the client, never timestamps or prompt similarity.
        threads.update(r["thread_id"] for r in candidates
                       if r.get("session_id") == session_id and r.get("thread_id"))
        while True:
            children = {r["thread_id"] for r in candidates
                        if r.get("parent_thread_id") in threads and r.get("thread_id")}
            if children <= threads:
                break
            threads.update(children)

    # The task owns previously accepted rows. Only newly scanned rows need
    # session attribution, since a scanner can also see parallel conversations.
    active = []
    for rec in current:
        belongs = rec.get("session_id") == session_id or (
            client == CLIENT_CODEX and rec.get("thread_id") in threads)
        if (rec.get("request_id") and belongs and rec.get("client") == client
                and _record_in_window(rec, start_ms, end_ms)):
            active.append(_observation(dict(rec)))
    if not active and _PERMISSION_DENIED_PATHS and metadata and not recover_phases:
        return [r for r in saved if not r.get("_excluded")], dict(
            metadata, status="permission_denied", permission_denied_paths=_PERMISSION_DENIED_PATHS[:5])
    missing = metadata.pop("_missing_index", None)
    if missing is not None:
        saved = token_store_requests(restore_index(overview.parent / TOKEN_FILE_NAME, missing, active))
    scanned = _windowed_scan(saved, active, tasks, scope, _phase_windows(overview, tasks))
    if recover_phases:
        baseline, _ = _partition([dict(r) for r in scanned], tasks, phases)
        added = [visit for visit in recovered if visit not in phases]
        phases = recovered
    records, excluded = _partition(scanned, tasks, phases)
    if recover_phases:
        _report_recovery(recover_phases, added, baseline, records)
    zones = _window_zones(overview.read_text(encoding="utf-8").split(START, 1)[0], tasks)
    collection = {
        "mode": "offline",
        "scanned_clients": [label],
        "task_windows": _format_windows(tasks, zones),
        "phase_windows": _format_windows(phases, zones),
        "scope": scope,
    }
    # Archive batches are final, never inputs to a later rescan or a reopened task.
    if metadata.get("excluded_archives"):
        collection["excluded_archives"] = metadata["excluded_archives"]
    if excluded:
        collection["excluded"] = compact_store_requests(excluded)
    denied = list(_PERMISSION_DENIED_PATHS)
    if not active and denied:
        collection["status"] = "permission_denied"
        collection["permission_denied_paths"] = denied[:5]
    elif client == CLIENT_CURSOR and not active:
        collection["status"] = "unobserved"
    return sorted(records, key=lambda r: (as_int(r.get("started_at")), str(r.get("request_id") or ""))), collection


def _atomic_write_text(path: Path, text: str, temp_name: str) -> None:
    """Atomically replace ``path`` while preserving original owner/group and mode."""
    orig_stat = None
    parent_stat = None
    try:
        orig_stat = path.stat()
    except OSError:
        try:
            parent_stat = path.parent.stat()
        except OSError:
            parent_stat = None
    temporary = path.with_name(temp_name)
    try:
        temporary.write_text(text, encoding="utf-8")
        if orig_stat is not None:
            try:
                os.chmod(temporary, orig_stat.st_mode & 0o7777)
            except OSError:
                pass
            if hasattr(os, "chown"):
                try:
                    os.chown(temporary, orig_stat.st_uid, orig_stat.st_gid)
                except OSError:
                    pass
        elif parent_stat is not None and hasattr(os, "chown"):
            try:
                os.chown(temporary, parent_stat.st_uid, parent_stat.st_gid)
            except OSError:
                pass
        temporary.replace(path)
    finally:
        if temporary.exists():
            try:
                temporary.unlink()
            except OSError:
                pass


def _store_turn(turn: dict) -> dict:
    """Normalize a slice before separating private identities from shared usage."""
    entry = dict(turn)
    entry.pop("transcript_path", None)
    entry.pop("_calls", None)
    entry.pop("_segment", None)
    if entry.pop("_opening_inflight", None):
        entry["opening_inflight"] = True
    _sanitize_prompt_fields(entry)
    calls = _call_count(turn)
    if calls > 1:
        entry["request_count"] = calls
        entry["covered_request_ids"] = _covered_ids(turn)
    else:
        entry.pop("covered_request_ids", None)
        entry.pop("request_count", None)
    return entry


def compact_store_requests(requests: list[dict]) -> list[dict]:
    """Keep one compact sum per turn, model and phase."""
    return [_store_turn(row) for row in _group_rows(requests, by_slice=True)]


def _canonical(value: Any) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode()


def _digest(payload: bytes) -> str:
    return hashlib.sha256(payload).hexdigest()


def _local_file(path: Path, kind: str, digest: str) -> Path:
    if not isinstance(digest, str) or not re.fullmatch("[a-f0-9]{64}", digest):
        raise ValueError("Invalid token index digest.")
    plans = path.parent.parent
    managed = plans.name == "plans" and plans.parent.name in (".wally", ".specs")
    root = plans.parent.parent if managed else path.parent
    target = root / ".wally" / "local" / kind / (digest + ".json")
    for item in (path, target):
        while item != root:
            if item.is_symlink():
                raise ValueError("Refusing a symbolic link in the token storage path.")
            item = item.parent
    return target


def _write_private(path: Path, kind: str, payload: bytes) -> str:
    """Publish an immutable file before its reference. Never invalidate the prior pair."""
    from tempfile import NamedTemporaryFile

    digest = _digest(payload)
    target = _local_file(path, kind, digest)
    directory = target.parent
    directory.mkdir(parents=True, mode=0o700, exist_ok=True)
    directory.chmod(0o700)
    ignore = directory.parent / ".gitignore"
    if ignore.is_symlink():
        raise ValueError("Refusing a symbolic link in local ignore rules.")
    if not ignore.exists():
        ignore.write_text("*\n", encoding="utf-8")
    else:
        rules = ignore.read_text(encoding="utf-8").splitlines()
        if rules[-1:] != ["*"] and rules[-2:] != ["/token-index/", "/token-audit/"]:
            with ignore.open("a", encoding="utf-8") as stream:
                stream.write("\n/token-index/\n/token-audit/\n")
    temporary = NamedTemporaryFile(dir=directory, delete=False)
    try:
        with temporary:
            temporary.write(payload)
            temporary.flush()
            os.fsync(temporary.fileno())
        os.replace(temporary.name, target)
    finally:
        Path(temporary.name).unlink(missing_ok=True)
    return digest


def _archive_excluded(path: Path, collection: dict) -> dict:
    """One byte-identical retry may restore a missing local batch, never count it twice."""
    batches = list(collection.get("excluded_archives", []))
    _validate_archives(batches)
    if not collection.get("excluded"):
        return collection
    rows = [_store_turn(r) for r in collection["excluded"]]
    payload = _canonical(rows)
    calls, tokens = _audit_totals(rows)
    batch = {"sha256": _digest(payload), "request_count": calls, "total_tokens": tokens}
    if batch not in batches:
        batches.append(batch)
        _validate_archives(batches)
    _write_private(path, "token-audit", payload)
    saved = dict(collection, excluded_archives=batches)
    del saved["excluded"]
    return saved


_ID_KEYS = {"requestid", "coveredrequestids", "requestids", "responseid", "generationid"}
_SCOPE_KEYS = ("session_id", "thread_id", "parent_thread_id")
_INDEX_KEYS = {"request_id", "covered_request_ids", "turn_id", "root_turn_id", *_SCOPE_KEYS}


def _identity_values(value, sensitive=False):
    if isinstance(value, dict):
        for key, item in value.items():
            yield from _identity_values(item, re.sub("[_-]", "", key).lower() in _ID_KEYS)
    elif isinstance(value, list):
        for item in value:
            yield from _identity_values(item, sensitive)
    elif sensitive and value:
        yield str(value)


def _split_identities(rows: list[dict], metadata: dict) -> tuple[list, dict, list]:
    """Remove identifiers recursively, including legacy request-derived turn keys."""
    ids = set(_identity_values([rows, metadata]))
    ids.update(rid.split(":", 1)[1] for rid in list(ids)
               if rid.startswith(("codex:", "cursor-cli:", "cursor-export:")))
    ids.discard("")
    embedded = [rid for rid in ids if len(rid) >= 8]

    def contains_id(value):
        # Ignore short fragments inside ordinary words, never an exact alias.
        return isinstance(value, str) and (
            value in ids or value.removeprefix("request:") in ids
            or any(rid in value for rid in embedded if len(rid) <= len(value)))

    turns = {}
    scopes = {}
    private = []
    public = []
    for row in rows:
        shared = dict(row)
        identity = {k: shared.pop(k) for k in ("request_id", "covered_request_ids") if k in shared}
        for key in _SCOPE_KEYS:
            value = row.get(key)
            if value and contains_id(str(value)):
                identity[key] = value
                shared[key] = f"local-scope:{scopes.setdefault(value, len(scopes))}"
        for key in ("turn_id", "root_turn_id"):
            turn = row.get(key)
            if turn and (str(turn).startswith("request:") or contains_id(str(turn))):
                identity[key] = turn
                ordinal = turns.setdefault((_scope(row), turn), len(turns))
                shared[key] = f"local-turn:{ordinal}"
        private.append(identity)
        public.append(shared)

    def scrub(value):
        if isinstance(value, dict):
            return {k: v if k in ("client", "model", "phase", "source", "agent_kind", "agent_type", "branch")
                    and isinstance(v, str) else scrub(v) for k, v in value.items()
                    if re.sub("[_-]", "", k).lower() not in _ID_KEYS}
        if isinstance(value, list):
            return [scrub(v) for v in value]
        if contains_id(value):
            return "[private]"
        return value

    return scrub(public), scrub(metadata), private


def _index_bytes(rows: list, metadata: dict, identities: list) -> bytes:
    bound = _canonical({"collection": metadata, "requests": rows})
    return _canonical({"version": 1, "ledger_sha256": _digest(bound), "requests": identities})


def public_store(path: Path, rows: list, collection: dict) -> dict:
    """Publish local evidence first. Callers atomically replace the public JSON last."""
    metadata = _archive_excluded(path, dict(collection))
    metadata.pop("index_sha256", None)
    metadata.pop("permission_denied_paths", None)
    metadata.pop("window_label", None)
    shared, metadata, identities = _split_identities(rows, metadata)
    # Validate the post-redaction shape before publishing either file. CLI
    # archival can also write a legacy snapshot without an overview refresh.
    for key, windows in zip(("task_windows", "phase_windows"), _read_windows(metadata)):
        if any(isinstance(item, list) for item in metadata.get(key, [])):
            metadata[key] = _format_windows(windows, {})
    payload = _index_bytes(shared, metadata, identities)
    metadata["index_sha256"] = _write_private(path, "token-index", payload)
    return {"version": 3, "updated_at": datetime.now().astimezone().isoformat(timespec="microseconds"),
            "collection": metadata, "requests": shared}


class IndexUnavailable(ValueError):
    """A shared summary alone does not authorize merging new calls into it."""


def _reconstruct(rows: list, active: list) -> list:
    """Propose identities only. The original SHA-256 must authenticate the entire proposal."""
    ordered = sorted(active, key=lambda r: (as_int(r.get("started_at")), r["request_id"]))
    candidates = []
    for row in rows:
        start = as_int(row.get("started_at"))
        end = as_int(row.get("last_started_at") or start)
        turn = row.get("root_turn_id") or row.get("turn_id")
        members = [r for r in ordered if _scope(r) == _scope(row)
                   and start <= as_int(r.get("started_at")) <= end
                   and (not turn or str(turn).startswith("local-turn:")
                        or (r.get("root_turn_id") or r.get("turn_id")) == turn)
                   and (r.get("model") or "unknown") == (row.get("model") or "unknown")]
        if not members:
            return []
        candidates.append(_store_turn(_merge_turn(list(_turn_rows(members)))))
    return _split_identities(candidates, {})[2]


def restore_index(path: Path, store: dict, active: list | None = None) -> dict:
    if store.get("version") != 3:
        return store
    rows = store["requests"]
    metadata = dict(store.get("collection") or {})
    digest = metadata.pop("index_sha256", None)
    problem = IndexUnavailable("Local token index missing or mismatched. Kept the previous snapshot. "
                               "Restore the matching index or rescan complete original logs.")
    try:
        target = _local_file(path, "token-index", digest)
        payload = target.read_bytes()
        if _digest(payload) != digest:
            raise ValueError
        identities = json.loads(payload)["requests"]
    except (OSError, ValueError, TypeError, KeyError):
        if active is None:
            raise problem from None
        identities = _reconstruct(rows, active)
    if (not isinstance(identities, list) or len(rows) != len(identities)
            or not all(isinstance(item, dict) and item.keys() <= _INDEX_KEYS for item in identities)
            or _digest(_index_bytes(rows, metadata, identities)) != digest):
        raise problem
    return dict(store, collection=metadata,
                requests=[dict(row, **item) for row, item in zip(rows, identities)])


def write_token_store(path: Path, requests: list[dict], collection: dict) -> None:
    store = public_store(path, compact_store_requests(requests), collection)
    payload = json.dumps(store, ensure_ascii=False, indent=2) + "\n"
    _atomic_write_text(path, payload, "token.json.tmp." + str(os.getpid()))


def git_user_name(repo: Path | None) -> str:
    raw = ""
    if repo is not None:
        try:
            raw = (
                subprocess.check_output(
                    ["git", "config", "user.name"],
                    cwd=str(repo),
                    stderr=subprocess.DEVNULL,
                    timeout=3,
                )
                .decode("utf-8", errors="replace")
                .strip()
            )
        except Exception:
            raw = ""
    if not raw:
        raw = (os.environ.get("USER") or os.environ.get("USERNAME") or "").strip()
    return re.sub(r"\s+", " ", re.sub(r"[\r\n|]+", " ", raw)).strip()


def meta_agent_label(item: dict) -> str:
    """Normalize client identity for concise 00-overview.md Meta Agent listing."""
    client = str(item.get("client") or "").strip()
    if client == CLIENT_CURSOR:
        return "Cursor"
    if client == CLIENT_CLAUDE:
        return "Claude"
    if client == CLIENT_ANTIGRAVITY:
        return "Antigravity"
    if client == CLIENT_CODEX:
        return "Codex"
    if client == CLIENT_CODEBUDDY or item.get("source") in CODEBUDDY_SOURCES:
        return "CodeBuddy"
    return ""


def summarize_overview_meta(requests: list[dict] | None, repo: Path | None = None) -> dict[str, str]:
    models: list[str] = []
    agents: list[str] = []
    for item in requests or []:
        if not isinstance(item, dict):
            continue
        model = re.sub(r"\s+", " ", re.sub(r"[\r\n|]+", " ", str(item.get("model") or ""))).strip()
        if model and model not in ("—", "-") and model not in models:
            models.append(model)
        agent = meta_agent_label(item)
        if agent and agent not in agents:
            agents.append(agent)
    return {
        "owner": git_user_name(repo) if repo is not None else "",
        "models": ", ".join(models),
        "agents": ", ".join(agents),
    }


def patch_overview_meta(text: str, *, owner: str = "", models: str = "", agents: str = "") -> str:
    """Backfill Meta Owner (only if blank) and observed Model/Agent rows in 00-overview.md."""
    meta_match = re.search(r"(?ms)(^##\s+Meta\b.*?)(?=^##\s+|\Z)", text)
    if not meta_match:
        return text
    section = meta_match.group(1)

    def _replace_row(sec: str, labels: str, value: str, *, only_if_empty: bool) -> str:
        if not value:
            return sec
        pattern = re.compile(rf"(?m)^(\|\s*(?:{labels})\s*\|)([^|\n]*)\|$")
        def _sub(match: re.Match) -> str:
            existing = match.group(2).strip()
            if only_if_empty and existing:
                return match.group(0)
            return f"{match.group(1)} {value} |"
        return pattern.sub(_sub, sec, count=1)

    section = _replace_row(section, r"Owner|\u8d1f\u8d23\u4eba", owner, only_if_empty=True)
    section = _replace_row(section, r"Model|\u6a21\u578b", models, only_if_empty=False)
    section = _replace_row(section, r"Agent|\u4f7f\u7528\u7684\s*Agent", agents, only_if_empty=False)
    return text[: meta_match.start(1)] + section + text[meta_match.end(1) :]


def patch_overview(
    path: Path,
    block: str,
    requests: list[dict] | None = None,
    repo: Path | None = None,
) -> None:
    text = path.read_text(encoding="utf-8")
    pattern = re.compile(
        re.escape(START) + r".*?" + re.escape(END)
        + r"\n?(?:\n?> (?:\u53e3\u5f84|\u7c92\u5ea6)\uff1a[^\n]*\n?)*",
        re.DOTALL,
    )
    if not pattern.search(text):
        raise RuntimeError(f"{path} missing Token marker")
    if text.count(START) != 1 or text.count(END) != 1:
        raise RuntimeError(f"{path} Token marker is not unique")
    updated, count = pattern.subn(lambda _: block.rstrip("\n") + "\n", text, count=1)
    if count != 1:
        raise RuntimeError(f"{path} Token marker is not unique")
    if requests is not None or repo is not None:
        meta = summarize_overview_meta(requests, repo=repo)
        updated = patch_overview_meta(
            updated,
            owner=meta["owner"],
            models=meta["models"],
            agents=meta["agents"],
        )
    _atomic_write_text(path, updated, path.name + ".tmp." + str(os.getpid()))


_PENDING_SYNC_REL = Path(".wally") / "local" / "pending_token_sync.json"
_POST_STOP_SYNC_LOG_REL = Path(".wally") / "local" / "post_stop_sync.log"
_POST_STOP_SYNC_TTL_SEC = 1800
_FALLBACK_SYNC_COMMIT_MSG = "chore(wally): sync final turn token usage"


def _git_run(repo: Path, args: list[str], *, timeout: int = 15, local_only: bool = False,
             stdin: str | None = None) -> subprocess.CompletedProcess:
    env = os.environ.copy()
    if local_only:
        env["GIT_NO_LAZY_FETCH"] = "1"
        env["GIT_ALLOW_PROTOCOL"] = ""
    env["GIT_TERMINAL_PROMPT"] = "0"
    return subprocess.run(
        ["git", *args],
        input=stdin,
        cwd=str(repo),
        env=env,
        text=True,
        capture_output=True,
        timeout=timeout,
        check=False,
    )


def _append_post_stop_log(repo: Path, record: dict) -> None:
    try:
        log_path = repo / _POST_STOP_SYNC_LOG_REL
        log_path.parent.mkdir(parents=True, exist_ok=True)
        payload = {"ts": int(time.time()), **record}
        with log_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(payload, ensure_ascii=False) + "\n")
    except OSError:
        pass


def arm_post_stop_sync(
    repo: Path,
    branch: str,
    overview: Path,
    *,
    auto_push: bool = False,
    remote: str = "origin",
    session_id: str = "",
) -> Path:
    """Record a one-shot marker so the Cursor stop hook syncs the final turn's token ledger."""
    head_res = _git_run(repo, ["rev-parse", "HEAD"], timeout=5)
    head_sha = (head_res.stdout or "").strip()
    if head_res.returncode != 0 or not head_sha:
        raise ValueError("Cannot read current Git HEAD SHA; commit first before arming post-stop sync.")
    repo_root = repo.resolve()
    overview_resolved = overview.resolve()
    overview_rel = overview_resolved.relative_to(repo_root).as_posix()
    token_rel = (overview_resolved.parent / TOKEN_FILE_NAME).relative_to(repo_root).as_posix()
    plan_dir_rel = overview_resolved.parent.relative_to(repo_root).as_posix()
    sid = (session_id or os.environ.get("CURSOR_CONVERSATION_ID") or "").strip()
    marker_path = repo / _PENDING_SYNC_REL
    marker_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": 1,
        "branch": branch,
        "head_sha": head_sha,
        "plan_dir": plan_dir_rel,
        "overview_rel": overview_rel,
        "token_rel": token_rel,
        "session_id": sid,
        "auto_push": bool(auto_push),
        "remote": (remote or "origin").strip() or "origin",
        "armed_at": int(time.time()),
    }
    _atomic_write_text(
        marker_path,
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        marker_path.name + ".tmp." + str(os.getpid()),
    )
    return marker_path


def run_post_stop_sync(repo: Path, session_id: str = "") -> tuple[str, str]:
    """Consume the pending post-stop marker and sync token.json + 00-overview.md via git.

    Strategy:
    1. Prefer ``git commit --amend --no-edit --only`` (+ ``git push --force-with-lease`` when authorized).
    2. If force-push is rejected or fails, roll back amend via ``git reset --soft <orig_head>``,
       create a fallback commit ``chore(wally): sync final turn token usage``, and run normal ``git push``.
    """
    pending_path = repo / _PENDING_SYNC_REL
    if not _safe_is_file(pending_path):
        return "no_pending", ""
    try:
        marker = json.loads(pending_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        try:
            pending_path.unlink()
        except OSError:
            pass
        return "invalid_marker", "corrupt marker removed"
    if not isinstance(marker, dict):
        try:
            pending_path.unlink()
        except OSError:
            pass
        return "invalid_marker", "non-dict marker removed"

    now_sec = int(time.time())
    armed_at = as_int(marker.get("armed_at"))
    if armed_at <= 0 or (now_sec - armed_at) > _POST_STOP_SYNC_TTL_SEC:
        try:
            pending_path.unlink()
        except OSError:
            pass
        _append_post_stop_log(repo, {"status": "expired", "branch": marker.get("branch", "")})
        return "expired", "marker expired"

    marker_sid = str(marker.get("session_id") or "").strip()
    cur_sid = str(session_id or "").strip()
    if marker_sid and cur_sid and marker_sid != cur_sid:
        return "session_mismatch", "kept for matching session"

    inflight_path = pending_path.with_name(f"{pending_path.name}.inflight.{os.getpid()}")
    try:
        os.rename(pending_path, inflight_path)
    except OSError:
        return "claimed_by_other", ""

    try:
        expected_branch = str(marker.get("branch") or "").strip()
        orig_head = str(marker.get("head_sha") or "").strip()
        overview_rel = str(marker.get("overview_rel") or "").strip()
        token_rel = str(marker.get("token_rel") or "").strip()
        auto_push = bool(marker.get("auto_push"))
        remote = str(marker.get("remote") or "origin").strip() or "origin"

        if not (expected_branch and orig_head and overview_rel and token_rel):
            _append_post_stop_log(repo, {"status": "invalid_marker", "branch": expected_branch})
            return "invalid_marker", "missing required fields"

        cur_branch = git_branch(repo)
        if cur_branch != expected_branch:
            _append_post_stop_log(
                repo,
                {"status": "branch_mismatch", "expected": expected_branch, "actual": cur_branch},
            )
            return "branch_mismatch", f"{cur_branch} != {expected_branch}"

        head_res = _git_run(repo, ["rev-parse", "HEAD"], timeout=5)
        cur_head = (head_res.stdout or "").strip()
        if head_res.returncode != 0 or cur_head != orig_head:
            _append_post_stop_log(
                repo,
                {"status": "head_mismatch", "branch": expected_branch, "expected": orig_head, "actual": cur_head},
            )
            return "head_mismatch", f"{cur_head} != {orig_head}"

        targets = [token_rel, overview_rel]
        target_set = set(targets)
        staged_res = _git_run(repo, ["diff", "--cached", "--name-only"], timeout=5)
        if staged_res.returncode != 0:
            return "git_error", "failed to inspect staged files"
        staged_files = [line.strip() for line in (staged_res.stdout or "").splitlines() if line.strip()]
        if any(path not in target_set for path in staged_files):
            _append_post_stop_log(repo, {"status": "dirty_index", "branch": expected_branch})
            return "dirty_index", "unrelated files staged"

        status_res = _git_run(repo, ["status", "--porcelain", "--", *targets], timeout=5)
        if status_res.returncode != 0 or not (status_res.stdout or "").strip():
            _append_post_stop_log(repo, {"status": "no_changes", "branch": expected_branch, "head": orig_head})
            return "no_changes", ""

        existing_targets = [rel for rel in targets if _safe_is_file(repo / rel)]
        if not existing_targets:
            return "no_changes", ""

        add_res = _git_run(repo, ["add", "--", *existing_targets], timeout=10)
        if add_res.returncode != 0:
            _append_post_stop_log(
                repo,
                {"status": "add_failed", "branch": expected_branch, "detail": (add_res.stderr or "")[:200]},
            )
            return "add_failed", (add_res.stderr or "")[:200]

        amend_res = _git_run(repo, ["commit", "--amend", "--no-edit", "--only", "--", *existing_targets], timeout=15)
        if amend_res.returncode != 0:
            _append_post_stop_log(
                repo,
                {"status": "amend_failed", "branch": expected_branch, "detail": (amend_res.stderr or "")[:200]},
            )
            return "amend_failed", (amend_res.stderr or "")[:200]

        amended_head = (_git_run(repo, ["rev-parse", "HEAD"], timeout=5).stdout or "").strip()
        if not auto_push:
            _append_post_stop_log(
                repo,
                {"status": "amended_local", "branch": expected_branch, "orig_head": orig_head, "new_head": amended_head},
            )
            return "amended_local", amended_head

        lease = f"--force-with-lease=refs/heads/{expected_branch}:{orig_head}"
        push_res = _git_run(
            repo,
            ["push", lease, remote, f"HEAD:refs/heads/{expected_branch}"],
            timeout=15,
        )
        if push_res.returncode == 0:
            _append_post_stop_log(
                repo,
                {"status": "amended_and_pushed", "branch": expected_branch, "orig_head": orig_head, "new_head": amended_head},
            )
            return "amended_and_pushed", amended_head

        # Force push failed (e.g., protected branch): roll back amend to orig_head and append a normal commit.
        reset_res = _git_run(repo, ["reset", "--soft", orig_head], timeout=10)
        if reset_res.returncode != 0:
            _append_post_stop_log(
                repo,
                {"status": "fallback_reset_failed", "branch": expected_branch, "detail": (reset_res.stderr or "")[:200]},
            )
            return "fallback_reset_failed", (reset_res.stderr or "")[:200]

        fallback_commit_res = _git_run(
            repo,
            ["commit", "-m", _FALLBACK_SYNC_COMMIT_MSG, "--only", "--", *existing_targets],
            timeout=15,
        )
        if fallback_commit_res.returncode != 0:
            _append_post_stop_log(
                repo,
                {"status": "fallback_commit_failed", "branch": expected_branch, "detail": (fallback_commit_res.stderr or "")[:200]},
            )
            return "fallback_commit_failed", (fallback_commit_res.stderr or "")[:200]

        fallback_head = (_git_run(repo, ["rev-parse", "HEAD"], timeout=5).stdout or "").strip()
        normal_push_res = _git_run(
            repo,
            ["push", remote, f"HEAD:refs/heads/{expected_branch}"],
            timeout=15,
        )
        if normal_push_res.returncode == 0:
            _append_post_stop_log(
                repo,
                {
                    "status": "fallback_commit_and_pushed",
                    "branch": expected_branch,
                    "orig_head": orig_head,
                    "new_head": fallback_head,
                    "force_push_error": (push_res.stderr or "")[:200],
                },
            )
            return "fallback_commit_and_pushed", fallback_head

        _append_post_stop_log(
            repo,
            {
                "status": "fallback_commit_push_failed",
                "branch": expected_branch,
                "orig_head": orig_head,
                "new_head": fallback_head,
                "force_push_error": (push_res.stderr or "")[:200],
                "normal_push_error": (normal_push_res.stderr or "")[:200],
            },
        )
        return "fallback_commit_push_failed", fallback_head
    finally:
        try:
            inflight_path.unlink()
        except OSError:
            pass


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("repo", nargs="?", default=None)
    parser.add_argument("--branch")
    parser.add_argument("--client", choices=SCANNERS)
    parser.add_argument("--session-id", default="")
    parser.add_argument("--session-marker", help="Fresh marker from this conversation")
    parser.add_argument("--new-session-marker", action="store_true",
                        help="Print a fresh marker for runtime session identification")
    parser.add_argument("--overview")
    parser.add_argument("--since", default="", help="Override window start (YYYY-MM-DD HH:MM:SS)")
    parser.add_argument("--until", default="", help="Override window end (YYYY-MM-DD HH:MM:SS)")
    parser.add_argument("--dry-run", action="store_true", help="Scan and print report without editing 00-overview.md")
    parser.add_argument("--quiet", action="store_true", help="Suppress stdout summary (used by checkpoint auto-refresh)")
    parser.add_argument("--force", action="store_true", help="Allow scanning on main/master/release branches")
    parser.add_argument("--uninstall-cursor-hook", action="store_true", help="Remove Wally user-level Cursor hook from ~/.cursor/hooks.json")
    parser.add_argument("--recover-phases", choices=("preview", "apply"),
                        help="Compare or restore this task's completed phase intervals from local Git history")
    parser.add_argument("--no-refresh", action="store_true", help="Use only the saved usage store")
    parser.add_argument("--arm-post-stop-sync", action="store_true", help="Arm one-shot Cursor stop hook sync for final turn token.json")
    parser.add_argument("--auto-push", action="store_true", help="Allow post-stop sync to push to remote (only with --arm-post-stop-sync)")
    parser.add_argument("--remote", default="origin", help="Git remote name for post-stop sync (default: origin)")
    parser.add_argument("--sync-post-stop", action="store_true", help="Execute pending post-stop git sync after refreshing token ledger")
    args = parser.parse_args()

    if args.recover_phases:
        if (args.no_refresh or args.dry_run or args.uninstall_cursor_hook or args.arm_post_stop_sync
                or args.sync_post_stop or args.new_session_marker or args.auto_push):
            parser.error("--recover-phases cannot be combined with replay, dry run or hook actions.")
        args.dry_run = args.recover_phases == "preview"

    if args.session_marker and (args.client or args.session_id):
        parser.error("--session-marker cannot be combined with --client or --session-id.")

    if args.new_session_marker:
        import uuid

        print(uuid.uuid4().hex)
        return 0

    if args.uninstall_cursor_hook:
        removed = uninstall_global_cursor_hook()
        print("[OK] Removed Wally hook from ~/.cursor/hooks.json" if removed else "[OK] No Wally hook found")
        return 0

    if not args.recover_phases and not args.dry_run and not args.no_refresh and _is_cursor_env(args.client):
        ensure_global_cursor_hook()

    repo = _resolve_repo_root(args.repo)
    if repo is None:
        print("[ERROR] Cannot find the .wally directory", file=sys.stderr)
        return 1
    branch = args.branch or git_branch(repo)
    if token_work_disabled(branch) and not (args.force or args.no_refresh):
        print(f"[SKIP] Token rollup is disabled for branch {branch!r}", file=sys.stderr)
        return 0
    overview = Path(args.overview) if args.overview else find_overview(repo, branch)
    if overview is None:
        print(f"[ERROR] Cannot find 00-overview.md for branch {branch!r}", file=sys.stderr)
        return 1

    if args.arm_post_stop_sync:
        try:
            marker_path = arm_post_stop_sync(
                repo,
                branch,
                overview,
                auto_push=args.auto_push,
                remote=args.remote,
                session_id=args.session_id,
            )
        except (OSError, ValueError) as exc:
            print("[ERROR] " + str(exc), file=sys.stderr)
            return 1
        if not args.quiet:
            mode = "amend+push (falls back to append commit if force-push fails)" if args.auto_push else "local amend only"
            print(f"[OK] Armed post-stop token sync marker({mode})→ {marker_path}")
        return 0

    warning = ""
    if args.no_refresh:
        token_file = overview.parent / TOKEN_FILE_NAME
        collection = {}
        requests = []
        try:
            store = json.loads(token_file.read_text(encoding="utf-8"))
            if not isinstance(store, dict) or not isinstance(store.get("requests", store.get("turns")), list):
                raise ValueError("invalid token store")
            requests = sorted(
                token_store_requests(store),
                key=lambda item: (as_int(item.get("started_at")), str(item.get("request_id") or "")),
            )
            metadata = store.get("collection") or {}
            if isinstance(metadata, dict):
                collection = metadata
            else:
                warning = "Usage collection status is unreadable."
        except (OSError, ValueError):
            warning = "Usage ledger missing or unreadable; do not assume zero usage."
    else:
        try:
            if args.session_marker:
                client, session_id, _ = locate_current_session(repo, args.session_marker)
                if not args.dry_run and client == CLIENT_CURSOR:
                    ensure_global_cursor_hook()
            else:
                client, session_id = current_session(args.client, args.session_id)
            requests, collection = collect_offline_requests(
                repo, branch, overview, client, session_id,
                since_arg=args.since, until_arg=args.until,
                **({"recover_phases": args.recover_phases} if args.recover_phases else {}),
            )
        except IndexUnavailable as exc:
            print("[WARN] " + str(exc), file=sys.stderr)
            return 2 if args.recover_phases else 0
        except (OSError, ValueError) as exc:
            print("[ERROR] " + str(exc), file=sys.stderr)
            return 2
        if args.recover_phases == "preview":
            return 0
        if not args.dry_run:
            token_path = overview.parent / TOKEN_FILE_NAME
            preserve_existing = (
                collection.get("status") == "permission_denied"
                and _safe_is_file(token_path)
                and not args.recover_phases
            )
            if not preserve_existing:
                try:
                    collection = _archive_excluded(token_path, collection)
                    write_token_store(token_path, requests, collection)
                except (OSError, ValueError) as exc:
                    print("[ERROR] " + str(exc), file=sys.stderr)
                    return 2
    if collection.get("status") == "permission_denied" and not warning:
        label = (collection.get("scanned_clients") or ["the current client"])[0]
        denied_paths = collection.get("permission_denied_paths") or []
        detail = f" ({denied_paths[0]})" if denied_paths and not args.no_refresh else ""
        if requests:
            warning = f"Sandbox permission limit: cannot read {label} local logs. Kept the existing snapshot and skipped this incremental collection."
        else:
            warning = f"Sandbox permission limit: cannot read {label} local logs. No usage collected this time (not zero usage)."
        print(f"[WARN] {warning}{detail}", file=sys.stderr)
    elif collection.get("status") == "unobserved" and not warning:
        warning = "Cursor session identified, but this refresh found no usable token usage."
    rendered = render(requests, TOKEN_FILE_NAME, collection, warning)
    if args.dry_run:
        print(rendered)
    else:
        patch_overview(overview, rendered, requests=requests, repo=repo)
        if args.sync_post_stop:
            try:
                run_post_stop_sync(repo, args.session_id or os.environ.get("CURSOR_CONVERSATION_ID") or "")
            except Exception as exc:
                _append_post_stop_log(repo, {"status": "unexpected_error", "detail": str(exc)[:200]})
    total = sum(
        as_int((item.get("usage") or {}).get("total_tokens")) for item in requests if _call_count(item)
    )
    cache_read = sum(
        as_int((item.get("usage") or {}).get("cache_read_tokens")) for item in requests if _call_count(item)
    )
    effective = sum(
        as_int((item.get("usage") or {}).get("uncached_input_tokens"))
        + as_int((item.get("usage") or {}).get("cache_write_tokens"))
        + as_int((item.get("usage") or {}).get("output_tokens"))
        for item in requests if _call_count(item)
    )
    credit = sum(
        as_float((item.get("usage") or {}).get("credit")) for item in requests if _call_count(item)
    )
    by_client: dict[str, int] = {}
    for item in requests:
        c = str(item.get("client") or "unknown")
        by_client[c] = by_client.get(c, 0) + _call_count(item)
    model_requests = sum(by_client.values())
    client_summary = ", ".join(f"{k}={v}" for k, v in sorted(by_client.items())) or "none"
    cache_detail = (
        f" (effective {effective:,}, cache read {cache_read:,})"
        if cache_read > 0 else ""
    )
    if not args.quiet:
        observed_total = f"{total:,}" if model_requests else "—"
        print(
            f"[OK] Observed token snapshot: {len(rollup_turns(requests))} conversation turns, "
            f"model requests {model_requests}({client_summary}), observed {observed_total} tokens{cache_detail}, "
            f"{format_credit(credit)} credit → {overview}"
        )
    return 0


if __name__ == "__main__":
    sys.exit(main())
