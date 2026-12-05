"""Post-Edit Hook handlers for Antigravity, Claude Code, and generic stdin JSON."""

from __future__ import annotations

import json
import sys
from pathlib import Path

from modern_java_guidance.config import load_config
from modern_java_guidance.detector import detect_project
from modern_java_guidance.scanner import Finding, scan_target


def extract_target_paths(payload: dict[str, object]) -> list[Path]:
    """Extract edited/created file paths from Antigravity or Claude Code hook payloads."""
    paths: list[Path] = []

    tool_call = payload.get("toolCall")
    if isinstance(tool_call, dict):
        args = tool_call.get("args")
        if isinstance(args, dict):
            for key in ("Path", "TargetFile", "path", "file_path", "target_file"):
                val = args.get(key)
                if isinstance(val, str) and val:
                    paths.append(Path(val))

    tool_input = payload.get("tool_input")
    if isinstance(tool_input, dict):
        for key in ("file_path", "path", "TargetFile", "Path"):
            val = tool_input.get(key)
            if isinstance(val, str) and val:
                paths.append(Path(val))

    direct = payload.get("file_path")
    if isinstance(direct, str) and direct:
        paths.append(Path(direct))

    seen: set[Path] = set()
    unique: list[Path] = []
    for p in paths:
        if p not in seen:
            seen.add(p)
            unique.append(p)
    return unique


def format_findings_message(findings: list[Finding]) -> str:
    lines = ["[modern-java-guidance] Java / Spring Boot guardrail findings:"]
    for f in findings:
        lines.append(
            f"- {f.file}:{f.line} [{f.rule_id}] ({f.severity}) {f.message} -> {f.modern_replacement}"
        )
    return "\n".join(lines)


def _is_scannable_file(path: Path) -> bool:
    if not path.is_file():
        return False
    if path.suffix == ".java":
        return True
    name = path.name
    lower = name.lower()
    if lower.startswith("application") and lower.endswith((".yml", ".yaml", ".properties")):
        return True
    return (
        name in {"pom.xml", "build.gradle", "build.gradle.kts", "libs.versions.toml", "Dockerfile"}
        or name.startswith("Dockerfile.")
        or name.endswith(".Dockerfile")
    )


def run_hook(
    hook_format: str,
    raw_stdin: str | None = None,
    *,
    strict: bool = False,
    profile_override: str | None = None,
) -> tuple[int, str, str]:
    """Process stdin hook JSON and return (exit_code, stdout_json, stderr_msg)."""
    text = raw_stdin if raw_stdin is not None else sys.stdin.read()
    if not text.strip():
        return 0, "{}", ""

    try:
        payload = json.loads(text)
    except json.JSONDecodeError:
        return 0, "{}", ""

    if not isinstance(payload, dict):
        return 0, "{}", ""

    target_files = [p for p in extract_target_paths(payload) if _is_scannable_file(p)]
    if not target_files:
        return 0, "{}", ""

    all_findings: list[Finding] = []
    for tf in target_files:
        profile = detect_project(tf)
        cfg = load_config(tf).with_profile(profile_override)
        all_findings.extend(scan_target(tf, profile, cfg))

    if not all_findings:
        return 0, "{}", ""

    summary = format_findings_message(all_findings)

    if hook_format == "claude":
        has_error = any(f.severity == "error" for f in all_findings)
        if has_error or strict:
            out = json.dumps(
                {
                    "decision": "block",
                    "reason": summary,
                },
                ensure_ascii=False,
            )
            return 0, out, ""
        out = json.dumps(
            {
                "hookSpecificOutput": {
                    "hookEventName": "PostToolUse",
                    "additionalContext": summary,
                }
            },
            ensure_ascii=False,
        )
        return 0, out, ""

    return 0, "{}", summary
