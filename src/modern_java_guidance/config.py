"""Zero-dependency `.mjg.toml` project configuration loader using Python 3.11+ stdlib `tomllib`."""

from __future__ import annotations

import re
import tomllib
from dataclasses import dataclass, field
from pathlib import Path

from modern_java_guidance.detector import ProjectProfile

VALID_PROFILES = frozenset({"all", "prod"})
VALID_SEVERITIES = frozenset({"error", "warning", "info"})


@dataclass(slots=True, frozen=True)
class CustomRule:
    rule_id: str
    severity: str
    pattern: re.Pattern[str]
    message: str
    modern_replacement: str
    file_globs: tuple[str, ...] = ("*.java",)


@dataclass(slots=True, frozen=True)
class MjgConfig:
    profile: str = "all"
    disabled_rules: frozenset[str] = frozenset()
    severity_overrides: dict[str, str] = field(default_factory=dict)
    forbid_controller_repository: bool = False
    custom_rules: tuple[CustomRule, ...] = ()
    source_file: str | None = None

    def with_profile(self, profile: str | None) -> MjgConfig:
        if not profile or profile == self.profile:
            return self
        return MjgConfig(
            profile=profile,
            disabled_rules=self.disabled_rules,
            severity_overrides=dict(self.severity_overrides),
            forbid_controller_repository=self.forbid_controller_repository,
            custom_rules=self.custom_rules,
            source_file=self.source_file,
        )


def _find_config_file(start_path: Path) -> Path | None:
    current = start_path.resolve()
    if current.is_file():
        current = current.parent
    for directory in [current, *current.parents]:
        candidate = directory / ".mjg.toml"
        if candidate.is_file():
            return candidate
        if (directory / ".git").exists():
            break
    return None


def load_config(start_path: Path) -> MjgConfig:
    """Load nearest `.mjg.toml` up to the repository root, or return defaults."""
    cfg_path = _find_config_file(start_path)
    if cfg_path is None:
        return MjgConfig()

    try:
        raw = tomllib.loads(cfg_path.read_text(encoding="utf-8", errors="replace"))
    except (tomllib.TOMLDecodeError, OSError):
        return MjgConfig(source_file=str(cfg_path))

    profile_raw = raw.get("profile", "all")
    profile = profile_raw.strip().lower() if isinstance(profile_raw, str) else "all"
    if profile not in VALID_PROFILES:
        profile = "all"

    rules_tbl = raw.get("rules", {})
    disabled: set[str] = set()
    severity_overrides: dict[str, str] = {}
    if isinstance(rules_tbl, dict):
        raw_disable = rules_tbl.get("disable", [])
        if isinstance(raw_disable, list):
            for item in raw_disable:
                if isinstance(item, str) and item.strip():
                    disabled.add(item.strip().upper())

        raw_sev = rules_tbl.get("severity", {})
        if isinstance(raw_sev, dict):
            for k, v in raw_sev.items():
                if isinstance(k, str) and isinstance(v, str) and v.strip().lower() in VALID_SEVERITIES:
                    severity_overrides[k.strip().upper()] = v.strip().lower()

    arch_tbl = raw.get("architecture", {})
    forbid_ctrl_repo = False
    if isinstance(arch_tbl, dict):
        forbid_ctrl_repo = bool(arch_tbl.get("forbid_controller_repository", False))

    custom_list: list[CustomRule] = []
    raw_customs = raw.get("custom_rules", [])
    if isinstance(raw_customs, list):
        for entry in raw_customs:
            if not isinstance(entry, dict):
                continue
            cid = entry.get("id")
            pat = entry.get("pattern")
            msg = entry.get("message")
            if not (isinstance(cid, str) and isinstance(pat, str) and isinstance(msg, str)):
                continue
            sev_raw = entry.get("severity", "warning")
            sev = sev_raw.strip().lower() if isinstance(sev_raw, str) else "warning"
            if sev not in VALID_SEVERITIES:
                sev = "warning"
            repl = entry.get("replacement", "Follow team convention.")
            if not isinstance(repl, str):
                repl = "Follow team convention."
            globs_raw = entry.get("file_globs", ["*.java"])
            globs: tuple[str, ...] = ("*.java",)
            if isinstance(globs_raw, list):
                cleaned = tuple(g for g in globs_raw if isinstance(g, str) and g.strip())
                if cleaned:
                    globs = cleaned
            try:
                compiled = re.compile(pat)
            except re.error:
                continue
            custom_list.append(
                CustomRule(
                    rule_id=cid.strip().upper(),
                    severity=sev,
                    pattern=compiled,
                    message=msg.strip(),
                    modern_replacement=repl.strip(),
                    file_globs=globs,
                )
            )

    return MjgConfig(
        profile=profile,
        disabled_rules=frozenset(disabled),
        severity_overrides=severity_overrides,
        forbid_controller_repository=forbid_ctrl_repo,
        custom_rules=tuple(custom_list),
        source_file=str(cfg_path),
    )


def _has_service_layer(root: Path) -> bool:
    skip_dirs = {"target", "build", ".gradle", ".git"}
    for p in root.rglob("*Service.java"):
        if any(part in skip_dirs for part in p.parts):
            continue
        return True
    return False


def generate_starter_config(root: Path, profile: ProjectProfile, *, selected_profile: str = "all") -> str:
    """Generate a tailored `.mjg.toml` starter based on the detected project stack."""
    java_label = str(profile.java_version) if profile.java_version is not None else f"auto ({profile.effective_java})"
    boot_label = ".".join(map(str, profile.spring_boot_version)) if profile.spring_boot_version else "none"
    has_service = _has_service_layer(root)

    lines = [
        f"# modern-java-guidance (mjg) project configuration",
        f"# Detected: Java {java_label} | Spring Boot {boot_label} | JPA={profile.uses_jpa} | Lombok={profile.uses_lombok} | WebFlux={profile.uses_webflux}",
        "",
        '# Rule profile: "all" (modern style + production footguns + bidirectional version safety)',
        '#               "prod" (production footguns, security, JPA/TX, and version safety only — no style nits)',
        f'profile = "{selected_profile if selected_profile in VALID_PROFILES else "all"}"',
        "",
        "[rules]",
        '# Disable noisy rules for your team (e.g. ["JAVA-003", "JAVA-004"])',
        "disable = []",
        "",
        '# Override severity per rule (e.g. { JPA-002 = "error", SPRING-001 = "error" })',
        "severity = {}",
        "",
        "[architecture]",
        "# Block @Controller / @RestController classes from injecting *Repository directly (ARCH-001)",
        f"forbid_controller_repository = {'true' if has_service else 'false'}",
        "",
        "# Example team-specific custom rule:",
        "# [[custom_rules]]",
        '# id = "TEAM-001"',
        '# severity = "warning"',
        '# pattern = "\\\\bRestTemplate\\\\b"',
        '# message = "Use our internal InternalHttpClient wrapper instead of raw RestTemplate."',
        '# replacement = "Inject InternalHttpClient."',
        "",
    ]
    return "\n".join(lines)
