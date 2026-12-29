#!/usr/bin/env python3
"""Lightweight SOP pre-commit gate: artifacts, non-empty templates, time log,
Meta fields, token usage, bound design cleanup, dirty staged files, and stage rules.

Standard library only, Python 3.6-compatible syntax. Checks are read-only;
--staged reads the Git index. Installed at .wally/scripts/sop_lint.py.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess
import sys

BASE_FILES = ["00-overview.md", "01-clarify.md", "02-plan.md", "03-implement.md"]
TIME_HEADINGS = ("时间记录", "Time Log", "Time log")
SKIP_RE = re.compile(r"(?:跳过|未执行|SKIPPED)\s*[:：]\s*\S+", re.I)
MISSING_VALUES = ("", "—", "-", "N/A", "待填写", "未记录", "TBD", "TODO")
DIRTY_STAGED_PATTERNS = (
    re.compile(r"(?:^|/)token\.json\.tmp\.[^/]+$"),
    re.compile(r"(?:^|/)\.wally/.*\.bk\.\d+$"),
)


def git(repo, *args):
    cmd = ["git", "-C", str(repo)] + list(args)
    return subprocess.check_output(cmd, stderr=subprocess.PIPE).decode("utf-8")


def section(text, names):
    if isinstance(names, str):
        names = (names,)
    for name in names:
        match = re.search(r"^## " + re.escape(name) + r"\s*\n(.*?)(?=^## |\Z)", text, re.M | re.S)
        if match:
            return match.group(1)
    return ""


def rows(text):
    return [
        [c.strip().strip("`") for c in re.split(r"(?<!\\)\|", line.strip())[1:-1]]
        for line in text.splitlines()
        if line.strip().startswith("|")
    ]


def meta(text):
    return {r[0]: r[1] for r in rows(section(text, "Meta")) if len(r) == 2}


def _meta_get(meta_map, *keys):
    for key in keys:
        if key in meta_map:
            return meta_map[key].strip()
    return ""


def check_times(overview, count):
    """Check one centralized time table and return (errors, skipped_steps)."""
    heading_hits = 0
    for heading in TIME_HEADINGS:
        heading_hits += len(re.findall(r"^## " + re.escape(heading) + r"\s*$", overview, re.M))
    if heading_hits != 1:
        return ["时间记录: overview 必须有且只有一个「## 时间记录」(或 ## Time Log) 章节"], set()
    body = re.sub(r"<!--.*?-->", "", section(overview, TIME_HEADINGS), flags=re.S)
    tables, table = [], []
    for line in body.splitlines() + [""]:
        if line.strip().startswith("|"):
            table.extend(rows(line))
        elif table:
            tables.append(table)
            table = []
    if len(tables) != 1:
        return ["时间记录: 各阶段须集中在同一张表，不能散放在其他章节或文本中"], set()
    header = tables[0][0]
    data = tables[0][1:]

    def column(*names):
        lower_names = tuple(n.lower() for n in names)
        for i, name in enumerate(header):
            if name in names or name.lower() in lower_names:
                return i
        return None

    number = column("#", "序号", "步骤", "阶段", "Step", "Stage")
    start = column("开始时间", "开始", "Start", "Start Time")
    end = column("结束时间", "结束", "End", "End Time")
    note = column("备注", "说明", "原因", "证据", "Notes", "Note", "Reason")
    if number is None or start is None or end is None:
        return ["时间记录: 表头须包含步骤编号、开始时间、结束时间；按模板整理已有记录，不要补造时间"], set()
    errors, seen, skipped = [], set(), set()
    for row in data:
        if all(re.fullmatch(r":?-+:?", cell) for cell in row):
            continue
        if len(row) != len(header):
            errors.append("时间记录: 表格列数与表头不一致，请整理到对应列")
            continue
        match = re.match(r"^0?([1-9])(?:\D|$)", row[number])
        if not match or not 1 <= int(match.group(1)) <= count:
            errors.append("时间记录: 无法识别阶段编号 " + row[number])
            continue
        step = int(match.group(1))
        if step in seen:
            errors.append("时间记录 %02d: 阶段重复，请保留一行，重做信息记备注" % step)
        seen.add(step)
        if note is not None and SKIP_RE.search(row[note]):
            skipped.add(step)
            continue
        if row[start] in MISSING_VALUES or row[end] in MISSING_VALUES:
            errors.append("时间记录 %02d: 未记录开始或结束时间；未执行请在备注写「跳过：具体原因」" % step)
    for step in range(1, count + 1):
        if step not in seen:
            errors.append("时间记录 %02d: 统一时间表缺少该阶段；已有记录移回此表，未执行写明跳过原因" % step)
    return errors, skipped


class Snapshot(object):
    def __init__(self, repo, staged):
        self.repo = repo
        self.staged = staged

    def read(self, relative):
        if self.staged:
            return git(self.repo, "show", ":" + relative)
        path = self.repo / relative
        path.resolve().relative_to(self.repo)
        return path.read_text(encoding="utf-8")

    def exists(self, relative):
        try:
            self.read(relative)
            return True
        except (OSError, ValueError, subprocess.CalledProcessError, UnicodeError):
            return False

    def list_staged_files(self):
        if not self.staged:
            return []
        raw = git(self.repo, "diff", "--cached", "--name-only", "-z")
        return [p for p in raw.split("\0") if p]


def select_task(snapshot, branch, task):
    if task:
        path = Path(task)
        path = (snapshot.repo / path).resolve() if not path.is_absolute() else path.resolve()
        rel = path.relative_to(snapshot.repo).as_posix()
        if not re.fullmatch(r"\.wally/plans/[^_./][^/]*", rel):
            raise ValueError("--task 必须是本仓库 .wally/plans/<任务> 目录")
        return rel
    if snapshot.staged:
        paths = git(snapshot.repo, "ls-files", "-z", "--", ".wally/plans").split("\0")
    else:
        plans_dir = snapshot.repo / ".wally/plans"
        paths = [
            p.relative_to(snapshot.repo).as_posix()
            for p in plans_dir.glob("*/00-overview.md")
        ] if plans_dir.is_dir() else []
    matches = []
    for p in paths:
        if not re.fullmatch(r"\.wally/plans/[^_./][^/]*/00-overview\.md", p):
            continue
        try:
            m = meta(snapshot.read(p))
        except (OSError, ValueError, subprocess.CalledProcessError, UnicodeError):
            continue
        if _meta_get(m, "分支", "Branch") == branch:
            matches.append(p)
    if len(matches) != 1:
        raise ValueError("当前分支对应任务不唯一（%d 个），请用 --task 指定" % len(matches))
    return Path(matches[0]).parent.as_posix()


def _normalize_for_template_cmp(text):
    cleaned = re.sub(r"<!--.*?-->", "", text or "", flags=re.S)
    return "\n".join(line.rstrip() for line in cleaned.strip().splitlines()).strip()


def _bound_design_paths(clarify_text, overview_text):
    found = []
    src_match = re.search(r"(?m)^-\s*Source:\s*(.+)$", clarify_text or "")
    if src_match:
        tokens = re.findall(r"`([^`]+)`", src_match.group(1))
        for tok in tokens:
            if tok.startswith(".wally/designs/") or tok == ".wally/plans/design.md":
                found.append(tok)
    row_match = re.search(r"SKIPPED:\s*design\.md\s*\(([^)]+)\)", overview_text or "")
    if row_match:
        tok = row_match.group(1).strip()
        if tok == "../design.md":
            tok = ".wally/plans/design.md"
        if tok.startswith(".wally/designs/") or tok == ".wally/plans/design.md":
            if tok not in found:
                found.append(tok)
    if ".wally/plans/design.md" not in found:
        found.append(".wally/plans/design.md")
    return found


def _collect_implement_custom_rules(repo):
    """Collect custom *.md and rules/*.md under .wally/stages/03-implement/."""
    stage_dir = repo / ".wally/stages/03-implement"
    if not stage_dir.is_dir() or stage_dir.is_symlink():
        return []
    found = []
    for item in sorted(stage_dir.iterdir()):
        if item.is_symlink() or not item.is_file():
            continue
        low = item.name.lower()
        if low.endswith(".md") and low not in ("readme.md", "standard.md"):
            found.append((".wally/stages/03-implement/" + item.name, item.name))
    rules_dir = stage_dir / "rules"
    if rules_dir.is_dir() and not rules_dir.is_symlink():
        for item in sorted(rules_dir.iterdir()):
            if item.is_symlink() or not item.is_file():
                continue
            low = item.name.lower()
            if low.endswith(".md") and low not in ("readme.md", "standard.md"):
                found.append((".wally/stages/03-implement/rules/" + item.name, item.name))
    return found


def lint(snapshot, task):
    errors = []
    contents = {}

    def read(name):
        try:
            text = snapshot.read("%s/%s" % (task, name))
            contents[name] = text
            return text
        except (OSError, ValueError, subprocess.CalledProcessError, UnicodeError):
            hint = "（请确认已 git add）" if snapshot.staged else ""
            errors.append("%s: 文件缺失或不可读%s" % (name, hint))
            contents[name] = ""
            return ""

    overview = read("00-overview.md")
    count = 4 if snapshot.exists("%s/04-review-commit.md" % task) else 6
    if count == 4:
        step_files = [
            (1, "01-clarify.md"),
            (2, "02-plan.md"),
            (3, "03-implement.md"),
            (4, "04-review-commit.md"),
        ]
    else:
        step4_name = "04-build.md" if snapshot.exists("%s/04-build.md" % task) else (
            "04-deploy.md" if snapshot.exists("%s/04-deploy.md" % task) else "04-build.md"
        )
        step_files = [
            (1, "01-clarify.md"),
            (2, "02-plan.md"),
            (3, "03-implement.md"),
            (4, step4_name),
            (5, "05-it.md"),
            (6, "06-review-commit.md"),
        ]

    for _step, name in step_files:
        read(name)

    time_errors, skipped_steps = check_times(overview, count)
    errors.extend(time_errors)

    # Non-empty template check for non-skipped steps
    for step, name in step_files:
        text = contents.get(name, "")
        if not text or step in skipped_steps:
            continue
        tpl_path = snapshot.repo / ".wally/templates" / name
        if tpl_path.is_file() and not tpl_path.is_symlink():
            try:
                tpl_text = tpl_path.read_text(encoding="utf-8")
                if _normalize_for_template_cmp(text) == _normalize_for_template_cmp(tpl_text):
                    errors.append("%s: 仍为空白模板，请填写真实阶段产物" % name)
            except OSError:
                pass

    # Meta required fields
    meta_map = meta(overview)
    for label, keys in (
        ("负责人/Owner", ("负责人", "Owner")),
        ("模型/Model", ("模型", "Model")),
        ("使用的 Agent/Agent", ("使用的 Agent", "Agent")),
    ):
        val = _meta_get(meta_map, *keys)
        if val in MISSING_VALUES:
            errors.append("00-overview.md Meta 缺少必填项: %s" % label)

    cvm_tapd_rule = snapshot.repo / ".wally/stages/06-commit/cvm-tapd.md"
    if cvm_tapd_rule.is_file() and not cvm_tapd_rule.is_symlink():
        issue_val = _meta_get(meta_map, "Issue", "需求单", "TAPD")
        if issue_val in MISSING_VALUES:
            errors.append("00-overview.md Meta 缺少 Issue（存在 06-commit/cvm-tapd.md，提交前必须关联 TAPD 单号）")

    # Token usage check
    token_raw = read("token.json")
    if token_raw:
        try:
            store = json.loads(token_raw)
            records = store.get("requests") if isinstance(store, dict) else None
            has_usage = isinstance(records, list) and any(
                isinstance(r, dict) and isinstance(r.get("usage"), dict) and r["usage"]
                for r in records
            )
            if not has_usage:
                errors.append("token.json: 尚无有效用量记录，请运行 python3 .wally/scripts/token_report.py")
        except ValueError:
            errors.append("token.json: 无法解析 JSON 用量记录")

    # Bound design file must be deleted before commit
    for design_rel in _bound_design_paths(contents.get("01-clarify.md", ""), overview):
        if snapshot.exists(design_rel):
            errors.append("%s: 绑定的需求设计文件尚未删除，提交前须先移除" % design_rel)

    # Custom stage 03 rules mention check
    impl_text = contents.get("03-implement.md", "")
    if impl_text and 3 not in skipped_steps:
        impl_lower = impl_text.lower()
        for rel_path, fname in _collect_implement_custom_rules(snapshot.repo):
            stem = fname[:-3] if fname.lower().endswith(".md") else fname
            if rel_path.lower() not in impl_lower and fname.lower() not in impl_lower and stem.lower() not in impl_lower:
                errors.append(
                    "03-implement.md: 未提及阶段自定义规则 %s（请确认已阅读并在 03-implement.md 留痕）" % rel_path
                )

    # Dirty staged files guard
    if snapshot.staged:
        for staged_path in snapshot.list_staged_files():
            for pat in DIRTY_STAGED_PATTERNS:
                if pat.search(staged_path):
                    errors.append("暂存区包含禁止提交的临时/备份文件: %s" % staged_path)
                    break

    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--repo", default=".")
    parser.add_argument("--task", help="任务目录；默认按当前分支定位")
    parser.add_argument("--staged", action="store_true", help="检查实际将提交的 Git 暂存区")
    args = parser.parse_args()
    try:
        repo = Path(git(Path(args.repo).resolve(), "rev-parse", "--show-toplevel").strip()).resolve()
        branch = git(repo, "branch", "--show-current").strip()
        snapshot = Snapshot(repo, args.staged)
        task = select_task(snapshot, branch, args.task)
        errors = lint(snapshot, task)
        for error in errors:
            print("[FAIL] " + error, file=sys.stderr)
        if errors:
            print("[FAIL] SOP lint: %d 项失败" % len(errors), file=sys.stderr)
            return 1
        mode = "暂存区" if args.staged else "工作区"
        print("[OK] SOP lint 通过：%s（%s）" % (task, mode))
        return 0
    except (OSError, ValueError, subprocess.CalledProcessError, UnicodeError) as exc:
        print("[FAIL] SOP lint: " + str(exc), file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
