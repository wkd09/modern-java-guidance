"""Export version-gated modern-java-guidance rules and scan findings (Semgrep YAML & SARIF 2.1.0)."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

from modern_java_guidance import __version__
from modern_java_guidance.detector import ProjectProfile
from modern_java_guidance.scanner import Finding


@dataclass(slots=True, frozen=True)
class SemgrepRuleSpec:
    rule_id: str
    semgrep_id: str
    min_java: int
    min_boot: tuple[int, int, int] | None
    severity: str  # ERROR, WARNING, INFO
    caught_by_javac: str
    message: str
    pattern_yaml: str
    in_prod_profile: bool = True


SEMGREP_RULES: tuple[SemgrepRuleSpec, ...] = (
    SemgrepRuleSpec(
        rule_id="JAVA-001",
        semgrep_id="mjg-java-001-legacy-date-api",
        min_java=16,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="Legacy mutable date/time API detected. Use java.time (Instant.now(), LocalDate, DateTimeFormatter).",
        pattern_yaml="""    pattern-either:
      - pattern: new Date()
      - pattern: new java.util.Date()
      - pattern: new SimpleDateFormat(...)
      - pattern: Calendar.getInstance(...)""",
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-002",
        semgrep_id="mjg-java-002-unmodifiable-aslist",
        min_java=16,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="Verbose pre-Java 9 unmodifiable collection boilerplate. Use List.of(...), Set.of(...), or Map.of(...).",
        pattern_yaml="""    pattern-either:
      - pattern: Collections.unmodifiableList(Arrays.asList(...))
      - pattern: Collections.unmodifiableSet(Arrays.asList(...))""",
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-003",
        semgrep_id="mjg-java-003-string-format",
        min_java=16,
        min_boot=None,
        severity="INFO",
        caught_by_javac="no",
        message="Prefer Java 15+ \"...\".formatted(args...) over static String.format(...) when no explicit Locale is needed.",
        pattern_yaml="""    patterns:
      - pattern: String.format($FMT, ...)
      - pattern-not: String.format((java.util.Locale $LOC), ...)
      - pattern-not: String.format(Locale.$LOC, ...)""",
        in_prod_profile=False,
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-004",
        semgrep_id="mjg-java-004-collectors-tolist",
        min_java=16,
        min_boot=None,
        severity="INFO",
        caught_by_javac="no",
        message="Verbose Collectors.toList() on Java 16+. Use Stream.toList() (or Collectors.toCollection(ArrayList::new) if a mutable list is required).",
        pattern_yaml="""    pattern: $STREAM.collect(Collectors.toList())""",
        in_prod_profile=False,
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-010",
        semgrep_id="mjg-java-010-platform-thread-pool",
        min_java=21,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="Platform thread pool used on Java 21+. Prefer Executors.newVirtualThreadPerTaskExecutor() for blocking I/O workloads (keep bounded pools for CPU-bound or rate-limited tasks).",
        pattern_yaml="""    pattern-either:
      - pattern: Executors.newFixedThreadPool(...)
      - pattern: Executors.newCachedThreadPool()""",
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-011",
        semgrep_id="mjg-java-011-sequenced-get-last",
        min_java=21,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="Manual last-element indexing on Java 21+. Use SequencedCollection.getLast().",
        pattern_yaml="""    pattern: $LIST.get($LIST.size() - 1)""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-001",
        semgrep_id="mjg-boot-001-javax-ee-import",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="ERROR",
        caught_by_javac="compile-error",
        message="Legacy javax.* EE import in Spring Boot 3.x+. Replace with jakarta.* (Jakarta EE 10).",
        pattern_yaml="""    pattern-regex: '^\\s*import\\s+javax\\.(persistence|validation|servlet|annotation|transaction|inject|mail|xml\\.bind|ws\\.rs)\\.'""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-002",
        semgrep_id="mjg-boot-002-websecurityconfigureradapter",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="ERROR",
        caught_by_javac="compile-error",
        message="WebSecurityConfigurerAdapter was removed in Spring Security 6 / Spring Boot 3. Declare a @Bean SecurityFilterChain method using HttpSecurity Lambda DSL.",
        pattern_yaml="""    pattern: |
      class $CLS extends WebSecurityConfigurerAdapter {
        ...
      }""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-003",
        semgrep_id="mjg-boot-003-resttemplate",
        min_java=17,
        min_boot=(3, 2, 0),
        severity="WARNING",
        caught_by_javac="no",
        message="Legacy RestTemplate used in Spring Boot 3.2+. Prefer RestClient (RestClient.builder()) or declarative @HttpExchange interfaces.",
        pattern_yaml="""    pattern-either:
      - pattern: new RestTemplate(...)
      - pattern: RestTemplate $VAR;
      - pattern: RestTemplate $VAR = ...;
      - pattern: RestTemplateBuilder $VAR;
      - pattern: $RET $METHOD(..., RestTemplateBuilder $VAR, ...) { ... }
      - pattern: $RET $METHOD(..., RestTemplate $VAR, ...) { ... }""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-004",
        semgrep_id="mjg-boot-004-autowired-field-injection",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="WARNING",
        caught_by_javac="no",
        message="Field injection with @Autowired hides dependencies and complicates unit testing. Prefer constructor injection with private final fields.",
        pattern_yaml="""    pattern: |
      @Autowired
      $TYPE $FIELD;""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-005",
        semgrep_id="mjg-boot-005-security-legacy-matchers",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="ERROR",
        caught_by_javac="compile-error",
        message="Removed Spring Security 5 matcher/authorization API. Use authorizeHttpRequests(auth -> auth.requestMatchers(...)).",
        pattern_yaml="""    pattern-either:
      - pattern: $HTTP.antMatchers(...)
      - pattern: $HTTP.mvcMatchers(...)
      - pattern: $HTTP.authorizeRequests(...)""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-006",
        semgrep_id="mjg-boot-006-csrf-chained-disable",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="ERROR",
        caught_by_javac="deprecated",
        message="Deprecated non-lambda .csrf().disable() syntax. Keep CSRF enabled by default; only use .csrf(AbstractHttpConfigurer::disable) for non-browser-attached credentials (e.g., Bearer JWT).",
        pattern_yaml="""    pattern: $HTTP.csrf().disable()""",
    ),
    SemgrepRuleSpec(
        rule_id="BOOT-008",
        semgrep_id="mjg-boot-008-mockbean-deprecated",
        min_java=17,
        min_boot=(3, 4, 0),
        severity="WARNING",
        caught_by_javac="deprecated",
        message="@MockBean / @SpyBean are deprecated in Spring Boot 3.4+. Use @MockitoBean / @MockitoSpyBean (org.springframework.test.context.bean.override.mockito.*).",
        pattern_yaml="""    pattern-either:
      - pattern: |
          @MockBean
          $TYPE $FIELD;
      - pattern: |
          @SpyBean
          $TYPE $FIELD;""",
    ),
    # --- Production Footguns (Version-Independent) ---
    SemgrepRuleSpec(
        rule_id="TX-001",
        semgrep_id="mjg-tx-001-transactional-private-final",
        min_java=8,
        min_boot=None,
        severity="ERROR",
        caught_by_javac="no",
        message="@Transactional on a private or final method is silently ignored by Spring AOP proxies.",
        pattern_yaml="""    pattern-either:
      - pattern: |
          @Transactional
          private $RET $METHOD(...) { ... }
      - pattern: |
          @Transactional(...)
          private $RET $METHOD(...) { ... }
      - pattern: |
          @Transactional
          public final $RET $METHOD(...) { ... }
      - pattern: |
          @Transactional(...)
          public final $RET $METHOD(...) { ... }""",
    ),
    SemgrepRuleSpec(
        rule_id="CONC-001",
        semgrep_id="mjg-conc-001-async-private-final",
        min_java=8,
        min_boot=None,
        severity="ERROR",
        caught_by_javac="no",
        message="@Async on a private or final method is silently bypassed by Spring AOP and runs synchronously.",
        pattern_yaml="""    pattern-either:
      - pattern: |
          @Async
          private $RET $METHOD(...) { ... }
      - pattern: |
          @Async(...)
          private $RET $METHOD(...) { ... }
      - pattern: |
          @Async
          public final $RET $METHOD(...) { ... }
      - pattern: |
          @Async(...)
          public final $RET $METHOD(...) { ... }""",
    ),
    SemgrepRuleSpec(
        rule_id="JPA-001",
        semgrep_id="mjg-jpa-001-entity-lombok-data",
        min_java=8,
        min_boot=None,
        severity="ERROR",
        caught_by_javac="no",
        message="Lombok @Data on a JPA @Entity triggers LAZY loading in equals/hashCode/toString and breaks Set identity. Use @Getter/@Setter instead.",
        pattern_yaml="""    pattern-either:
      - pattern: |
          @Entity
          @Data
          class $CLS { ... }
      - pattern: |
          @Data
          @Entity
          class $CLS { ... }""",
    ),
    SemgrepRuleSpec(
        rule_id="JPA-002",
        semgrep_id="mjg-jpa-002-manytoone-eager-default",
        min_java=8,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="@ManyToOne / @OneToOne defaults to FetchType.EAGER. Specify fetch = FetchType.LAZY explicitly.",
        pattern_yaml="""    pattern-either:
      - pattern: |
          @ManyToOne
          $TYPE $FIELD;
      - pattern: |
          @OneToOne
          $TYPE $FIELD;""",
    ),
    SemgrepRuleSpec(
        rule_id="SPRING-001",
        semgrep_id="mjg-spring-001-new-objectmapper",
        min_java=8,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="Instantiating new ObjectMapper() drops Spring Boot Jackson auto-configuration. Inject the Spring-managed ObjectMapper bean.",
        pattern_yaml="""    pattern: new ObjectMapper()""",
    ),
    SemgrepRuleSpec(
        rule_id="JAVA-020",
        semgrep_id="mjg-java-020-bigdecimal-double",
        min_java=8,
        min_boot=None,
        severity="ERROR",
        caught_by_javac="no",
        message="Passing a double literal to new BigDecimal(double) introduces binary precision errors. Use new BigDecimal(\"...\") or BigDecimal.valueOf(...).",
        pattern_yaml="""    pattern-regex: '\\bnew\\s+BigDecimal\\s*\\(\\s*\\d+\\.\\d+[dDfF]?\\s*\\)'""",
    ),
    SemgrepRuleSpec(
        rule_id="OPS-001",
        semgrep_id="mjg-ops-001-printstacktrace",
        min_java=8,
        min_boot=None,
        severity="WARNING",
        caught_by_javac="no",
        message="e.printStackTrace() bypasses structured SLF4J logging. Use log.error(\"msg\", e).",
        pattern_yaml="""    pattern: $E.printStackTrace()""",
    ),
)


def _yaml_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace('"', '\\"')


def filter_semgrep_rules(profile: ProjectProfile, *, rule_profile: str = "all") -> list[SemgrepRuleSpec]:
    java_ver = profile.effective_java
    boot_ver = profile.effective_boot
    selected: list[SemgrepRuleSpec] = []
    for spec in SEMGREP_RULES:
        if rule_profile == "prod" and not spec.in_prod_profile:
            continue
        if java_ver < spec.min_java:
            continue
        if spec.min_boot is not None:
            if boot_ver is None or boot_ver < spec.min_boot:
                continue
        selected.append(spec)
    return selected


def export_semgrep_yaml(profile: ProjectProfile, *, rule_profile: str = "all") -> str:
    """Generate a valid Semgrep YAML ruleset filtered for the given ProjectProfile."""
    selected = filter_semgrep_rules(profile, rule_profile=rule_profile)
    boot_str = ".".join(map(str, profile.effective_boot)) if profile.effective_boot else "none"
    lines: list[str] = [
        f"# Generated by modern-java-guidance (mjg) for Java {profile.effective_java}, Spring Boot {boot_str}",
        "# Run with: semgrep --config <this-file.yaml> .",
    ]
    if not selected:
        lines.append("rules: []")
        return "\n".join(lines) + "\n"

    lines.append("rules:")
    for spec in selected:
        min_boot_label = ".".join(map(str, spec.min_boot)) if spec.min_boot else "none"
        lines.append(f"  - id: {spec.semgrep_id}")
        lines.append("    languages: [java]")
        lines.append(f"    severity: {spec.severity}")
        lines.append(f'    message: "{_yaml_escape(spec.message)}"')
        lines.append("    metadata:")
        lines.append(f'      mjg_rule_id: "{spec.rule_id}"')
        lines.append(f"      min_java: {spec.min_java}")
        lines.append(f'      min_boot: "{min_boot_label}"')
        lines.append(f'      caught_by_javac: "{spec.caught_by_javac}"')
        lines.append("      category: best-practice")
        lines.append(spec.pattern_yaml)
    return "\n".join(lines) + "\n"


_SARIF_LEVEL = {
    "error": "error",
    "warning": "warning",
    "info": "note",
}


def _to_sarif_uri(file_path: str, base_dir: Path | None) -> str:
    p = Path(file_path)
    if base_dir is not None:
        try:
            rel = p.resolve().relative_to(base_dir.resolve())
            return rel.as_posix()
        except ValueError:
            pass
    return p.as_posix().lstrip("./")


def export_sarif_json(
    findings: list[Finding],
    profile: ProjectProfile,
    base_dir: Path | None = None,
) -> str:
    """Render scan findings as OASIS SARIF 2.1.0 JSON for GitHub Code Scanning."""
    rules_by_id: dict[str, dict[str, object]] = {}
    results: list[dict[str, object]] = []

    for f in findings:
        level = _SARIF_LEVEL.get(f.severity, "warning")
        if f.rule_id not in rules_by_id:
            rules_by_id[f.rule_id] = {
                "id": f.rule_id,
                "name": f.rule_id,
                "shortDescription": {"text": f.message},
                "help": {
                    "text": f"{f.message} Modern replacement: {f.modern_replacement}",
                },
                "defaultConfiguration": {"level": level},
                "properties": {
                    "tags": ["java", "spring-boot", "modernization"],
                    "caught_by_javac": f.caught_by_javac,
                },
            }

        results.append(
            {
                "ruleId": f.rule_id,
                "level": level,
                "message": {
                    "text": f"{f.message} Modern replacement: {f.modern_replacement}",
                },
                "locations": [
                    {
                        "physicalLocation": {
                            "artifactLocation": {
                                "uri": _to_sarif_uri(f.file, base_dir),
                            },
                            "region": {
                                "startLine": f.line,
                            },
                        }
                    }
                ],
                "properties": {
                    "caught_by_javac": f.caught_by_javac,
                    "legacy_snippet": f.legacy_snippet,
                },
            }
        )

    sarif_doc: dict[str, object] = {
        "$schema": "https://json.schemastore.org/sarif-2.1.0.json",
        "version": "2.1.0",
        "runs": [
            {
                "tool": {
                    "driver": {
                        "name": "modern-java-guidance",
                        "version": __version__,
                        "informationUri": "https://github.com/wkd09/modern-java-guidance",
                        "rules": list(rules_by_id.values()),
                    }
                },
                "invocations": [
                    {
                        "executionSuccessful": True,
                        "properties": profile.to_dict(),
                    }
                ],
                "results": results,
            }
        ],
    }
    return json.dumps(sarif_doc, indent=2) + "\n"
