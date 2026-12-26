"""CLI: prompt-inject-lint scan <file|dir> [--format text|json] [--fail-on high|medium|low|none]"""
from __future__ import annotations

import argparse
import json
import os
import sys

from . import Report, scan

SEV_ORDER = {"low": 1, "medium": 2, "high": 3}


def render_text(reports: list[Report]) -> str:
    lines = []
    total = 0
    for r in reports:
        lines.append(f"prompt-inject-lint: {r.path} -> {len(r.findings)} finding(s)")
        for f in r.findings:
            lines.append(f"  {f.severity:6} {f.rule} {r.path}:{f.line}:{f.col} {f.message} :: {f.text!r}")
            total += 1
    for r in reports:
        for note in r.notes:
            lines.append(f"note: {note}")
    lines.append(f"total: {total} finding(s) across {len(reports)} file(s)")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="prompt-inject-lint")
    ap.add_argument("path", help="file or directory")
    ap.add_argument("--format", choices=("text", "json"), default="text")
    ap.add_argument("--fail-on", choices=(*SEV_ORDER, "none"), default="none")
    args = ap.parse_args(argv)

    if not os.path.exists(args.path):
        print(f"prompt-inject-lint: error: path does not exist: {args.path}", file=sys.stderr)
        return 2
    targets = []
    if os.path.isdir(args.path):
        for root, _dirs, files in os.walk(args.path):
            for name in files:
                if name.lower().endswith((".txt", ".md", ".json", ".prompt", ".yaml", ".yml")):
                    targets.append(os.path.join(root, name))
    else:
        targets.append(args.path)

    reports = []
    for target in sorted(targets):
        try:
            with open(target, encoding="utf-8-sig", errors="replace") as fh:
                reports.append(scan(fh.read(), path=os.path.relpath(target, args.path) if os.path.isdir(args.path) else target))
        except OSError as exc:
            print(f"prompt-inject-lint: error: {exc}", file=sys.stderr)
            return 2

    if args.format == "json":
        print(json.dumps([r.as_dict() for r in reports], indent=2, ensure_ascii=False))
    else:
        print(render_text(reports))

    if args.fail_on != "none":
        threshold = SEV_ORDER[args.fail_on]
        if any(SEV_ORDER.get(f.severity, 0) >= threshold for r in reports for f in r.findings):
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
