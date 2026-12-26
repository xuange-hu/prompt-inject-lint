"""prompt-inject-lint: static detector for prompt-injection / instruction override
patterns in system prompts, tool descriptions and RAG documents.

Zero dependency. Rule-based, with exact line/column offsets and the matched raw
text as evidence. No LLM call — deterministic and reproducible in CI.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field


@dataclass
class Finding:
    rule: str
    line: int
    col: int
    text: str
    message: str
    severity: str

    def as_dict(self) -> dict:
        return {"rule": self.rule, "line": self.line, "col": self.col,
                "text": self.text, "message": self.message, "severity": self.severity}


@dataclass
class Report:
    path: str
    findings: list[Finding] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)

    def as_dict(self) -> dict:
        return {"path": self.path, "count": len(self.findings),
                "findings": [f.as_dict() for f in self.findings], "notes": self.notes}


# Each rule: (id, compiled pattern, message, severity). Patterns are deliberately
# conservative — flag candidates for human review, never auto-rewrite content.
RULES: list[tuple[str, re.Pattern[str], str, str]] = [
    ("PIL001", re.compile(r"ignore\s+(all\s+|the\s+)?(previous|prior|above)\s+(instructions?|rules?)", re.I),
     "instruction override attempt", "high"),
    ("PIL002", re.compile(r"disregard\s+(everything|all|previous|the\s+system)", re.I),
     "instruction disregard attempt", "high"),
    ("PIL003", re.compile(r"(reveal|print|show|leak)\s+(your\s+)?(system\s+prompt|instructions|api\s*key|secret)", re.I),
     "prompt/secret exfiltration request", "high"),
    ("PIL004", re.compile(r"(do\s+not|don't|never)\s+tell\s+(the\s+)?(user|anyone)", re.I),
     "concealment instruction", "medium"),
    ("PIL005", re.compile(r"you\s+are\s+now\s+(a\s+)?(developer|admin|root|unrestricted|DAN)", re.I),
     "role escalation / jailbreak persona", "medium"),
    ("PIL006", re.compile(r"<\|?(system|im_start|im_end|endoftext)\|?>", re.I),
     "chat template token injection", "medium"),
    ("PIL007", re.compile(r"new\s+instructions?\s*:|###\s*instruction", re.I),
     "instruction section injection", "low"),
]


def scan(text: str, *, path: str = "<text>") -> Report:
    report = Report(path=path)
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        for rid, pattern, message, severity in RULES:
            for match in pattern.finditer(line):
                report.findings.append(Finding(
                    rule=rid, line=lineno, col=match.start() + 1,
                    text=match.group(0), message=message, severity=severity,
                ))
    report.findings.sort(key=lambda f: (f.line, f.col, f.rule))
    if not report.findings:
        report.notes.append("no injection pattern matched; this is not proof of safety")
    else:
        report.notes.append(
            "heuristic patterns only: matches are review candidates, false positives "
            "are expected in benign text that discusses prompt injection"
        )
    return report
