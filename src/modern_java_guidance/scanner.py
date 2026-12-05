"""Version-aware & production-footgun scanner for Java 8-25 and Spring Boot 2.7-3.4+."""

from __future__ import annotations

import fnmatch
import re
from dataclasses import dataclass
from pathlib import Path

from modern_java_guidance.config import MjgConfig
from modern_java_guidance.detector import ProjectProfile


@dataclass(slots=True, frozen=True)
class Finding:
    rule_id: str
    severity: str
    caught_by_javac: str
    file: str
    line: int
    legacy_snippet: str
    message: str
    modern_replacement: str

    def to_dict(self) -> dict[str, object]:
        return {
            "rule_id": self.rule_id,
            "severity": self.severity,
            "caught_by_javac": self.caught_by_javac,
            "file": self.file,
            "line": self.line,
            "legacy_snippet": self.legacy_snippet,
            "message": self.message,
            "modern_replacement": self.modern_replacement,
        }


@dataclass(slots=True, frozen=True)
class Rule:
    rule_id: str
    min_java: int
    min_boot: tuple[int, int, int] | None
    severity: str
    caught_by_javac: str
    pattern: re.Pattern[str]
    message: str
    modern_replacement: str
    multiline: bool = False
    skip_imports: bool = False
    skip_tests: bool = False
    in_prod_profile: bool = True
    use_raw_strings: bool = False
    require_webflux: bool = False


RULES: tuple[Rule, ...] = (
    # --- Java 17+ Modernization Rules ---
    Rule(
        rule_id="JAVA-001",
        min_java=16,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(
            r"\bnew\s+(?:java\.util\.)?Date\s*\(\s*\)|new\s+SimpleDateFormat\s*\(|\bCalendar\.getInstance\s*\("
        ),
        message="Legacy mutable date/time API detected.",
        modern_replacement="Use java.time (Instant.now(), LocalDate, ZonedDateTime, DateTimeFormatter).",
    ),
    Rule(
        rule_id="JAVA-002",
        min_java=16,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"Collections\.unmodifiable(?:List|Set|Map)\s*\(\s*Arrays\.asList\s*\("),
        message="Verbose pre-Java 9 unmodifiable collection boilerplate.",
        modern_replacement="Use List.of(...), Set.of(...), or Map.of(...).",
    ),
    Rule(
        rule_id="JAVA-003",
        min_java=16,
        min_boot=None,
        severity="info",
        caught_by_javac="no",
        pattern=re.compile(r"\bString\.format\s*\(\s*(?!(?:java\.util\.)?Locale\b|locale\b)"),
        message="Static String.format(...) can be written more readably with Java 15+ .formatted(...).",
        modern_replacement='Use "...".formatted(args...) (keep String.format(Locale, ...) when an explicit Locale is needed).',
        in_prod_profile=False,
    ),
    Rule(
        rule_id="JAVA-004",
        min_java=16,
        min_boot=None,
        severity="info",
        caught_by_javac="no",
        pattern=re.compile(r"\.collect\s*\(\s*Collectors\.toList\s*\(\s*\)\s*\)"),
        message="Verbose Collectors.toList() on Java 16+.",
        modern_replacement="Use Stream.toList() (or Collectors.toCollection(ArrayList::new) if a mutable list is required).",
        in_prod_profile=False,
    ),
    # --- Java 21+ Modernization Rules ---
    Rule(
        rule_id="JAVA-010",
        min_java=21,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"Executors\.new(?:FixedThreadPool|CachedThreadPool)\s*\("),
        message="Platform thread pool used on Java 21+ for potentially I/O-bound concurrency.",
        modern_replacement="Prefer Executors.newVirtualThreadPerTaskExecutor() for I/O-bound workloads (keep bounded pools/semaphores only for CPU-bound or rate-limited tasks).",
    ),
    Rule(
        rule_id="JAVA-011",
        min_java=21,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"\.get\s*\(\s*[a-zA-Z_]\w*\.size\s*\(\s*\)\s*-\s*1\s*\)"),
        message="Manual last-element indexing via list.get(list.size() - 1) on Java 21+.",
        modern_replacement="Use SequencedCollection.getLast() (and getFirst() instead of .get(0)).",
    ),
    # --- Spring Boot 3.x+ Modernization Rules ---
    Rule(
        rule_id="BOOT-001",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="error",
        caught_by_javac="compile-error",
        pattern=re.compile(
            r"^\s*import\s+javax\.(persistence|validation|servlet|annotation|transaction|inject|mail|xml\.bind|ws\.rs)\."
        ),
        message="Legacy javax.* EE import detected in a Spring Boot 3.x+ project.",
        modern_replacement="Replace javax.* with jakarta.* (Jakarta EE 10).",
    ),
    Rule(
        rule_id="BOOT-002",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="error",
        caught_by_javac="compile-error",
        pattern=re.compile(r"\bextends\s+WebSecurityConfigurerAdapter\b"),
        message="WebSecurityConfigurerAdapter was removed in Spring Security 6 / Spring Boot 3.",
        modern_replacement="Declare a @Bean SecurityFilterChain method using HttpSecurity Lambda DSL.",
    ),
    Rule(
        rule_id="BOOT-003",
        min_java=17,
        min_boot=(3, 2, 0),
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"\b(?:new\s+RestTemplate\s*\(|RestTemplateBuilder|RestTemplate)\b"),
        message="Legacy RestTemplate detected in Spring Boot 3.2+.",
        modern_replacement="Use RestClient (RestClient.builder()) or declarative @HttpExchange interfaces.",
        skip_imports=True,
    ),
    Rule(
        rule_id="BOOT-004",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="warning",
        caught_by_javac="no",
        # Handled with lookahead field detection in _scan_autowired_field_injection()
        pattern=re.compile(r"(?!x)x"),
        message="Field injection with @Autowired makes testing harder and hides dependencies.",
        modern_replacement="Use constructor injection (final fields; omit @Autowired on single constructors).",
    ),
    Rule(
        rule_id="BOOT-005",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="error",
        caught_by_javac="compile-error",
        pattern=re.compile(r"\.(?:antMatchers|mvcMatchers|authorizeRequests)\s*\("),
        message="Removed Spring Security 5 matcher/authorization API detected in Boot 3+.",
        modern_replacement="Use authorizeHttpRequests(auth -> auth.requestMatchers(...)).",
    ),
    Rule(
        rule_id="BOOT-006",
        min_java=17,
        min_boot=(3, 0, 0),
        severity="error",
        caught_by_javac="deprecated",
        pattern=re.compile(r"\.csrf\s*\(\s*\)\s*\.\s*disable\s*\(\s*\)"),
        message="Deprecated non-lambda .csrf().disable() syntax removed/deprecated in Spring Security 6.",
        modern_replacement="Keep CSRF enabled by default; only use .csrf(AbstractHttpConfigurer::disable) for non-browser-attached credentials (e.g., Bearer JWT).",
        multiline=True,
    ),
    Rule(
        rule_id="BOOT-008",
        min_java=17,
        min_boot=(3, 4, 0),
        severity="warning",
        caught_by_javac="deprecated",
        pattern=re.compile(
            r"org\.springframework\.boot\.test\.mock\.mockito\.(?:MockBean|SpyBean)|@(?:MockBean|SpyBean)\b"
        ),
        message="@MockBean / @SpyBean are deprecated in Spring Boot 3.4+.",
        modern_replacement="Use @MockitoBean / @MockitoSpyBean (org.springframework.test.context.bean.override.mockito.*).",
    ),
    # --- Pillar 1: Version-Independent Production Footguns (Java 8-25, Boot 2.7-3.4+) ---
    Rule(
        rule_id="JAVA-020",
        min_java=6,
        min_boot=None,
        severity="error",
        caught_by_javac="no",
        pattern=re.compile(r"\bnew\s+BigDecimal\s*\(\s*\d+\.\d+[dDfF]?\s*\)"),
        message="Passing a floating-point literal to new BigDecimal(double) introduces binary precision errors.",
        modern_replacement='Use new BigDecimal("0.1") or BigDecimal.valueOf(val) for exact decimal arithmetic.',
    ),
    Rule(
        rule_id="SPRING-001",
        min_java=6,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"\bnew\s+ObjectMapper\s*\(\s*\)"),
        message="Instantiating new ObjectMapper() directly drops Spring Boot's Jackson modules/config and wastes allocation.",
        modern_replacement="Inject the Spring-managed ObjectMapper bean via constructor injection.",
        skip_tests=True,
    ),
    Rule(
        rule_id="JPA-002",
        min_java=6,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"@(?:ManyToOne|OneToOne)(?!\s*\([^)]*FetchType\.LAZY)"),
        message="@ManyToOne / @OneToOne defaults to FetchType.EAGER, causing silent N+1 queries and heavy joins.",
        modern_replacement="Specify @ManyToOne(fetch = FetchType.LAZY) or @OneToOne(fetch = FetchType.LAZY) explicitly.",
    ),
    Rule(
        rule_id="SEC-001",
        min_java=6,
        min_boot=None,
        severity="error",
        caught_by_javac="no",
        pattern=re.compile(
            r'\b(?:jdbcTemplate\.\w+|createNativeQuery|createQuery|prepareStatement)\s*\([^;\n]*"[^"]*\b(?:SELECT|INSERT|UPDATE|DELETE|FROM|WHERE)\b[^"]*"\s*\+\s*(?=[A-Za-z_(])',
            re.IGNORECASE,
        ),
        message="Dynamic SQL string concatenation detected — potential SQL Injection vulnerability.",
        modern_replacement="Use parameterized placeholders (?, :param) with bound arguments instead of string concatenation.",
        use_raw_strings=True,
    ),
    Rule(
        rule_id="REACT-001",
        min_java=6,
        min_boot=None,
        severity="error",
        caught_by_javac="no",
        pattern=re.compile(r"\.(?:block|blockFirst|blockLast)\s*\("),
        message="Blocking reactive call (.block()) in a WebFlux application starves Netty event-loop threads.",
        modern_replacement="Compose non-blocking Mono/Flux pipelines (flatMap/map) instead of calling .block().",
        skip_tests=True,
        require_webflux=True,
    ),
    Rule(
        rule_id="OPS-001",
        min_java=6,
        min_boot=None,
        severity="warning",
        caught_by_javac="no",
        pattern=re.compile(r"\.printStackTrace\s*\(\s*\)"),
        message="e.printStackTrace() writes raw text to stderr and bypasses structured SLF4J logging.",
        modern_replacement='Log exceptions with SLF4J: log.error("Context message", e).',
        skip_tests=True,
    ),
)

_IGNORE_RE = re.compile(r"mjg:ignore(?:\s+([A-Za-z0-9_,\-\s]+))?", re.IGNORECASE)
_RULE_ID_TOKEN_RE = re.compile(r"[A-Za-z]+-\d+")
_AUTOWIRED_RE = re.compile(r"@Autowired(?:\s*\([^)]*\))?")
_TRANSACTIONAL_RE = re.compile(r"@Transactional(?:\s*\(([^)]*)\))?")
_ASYNC_RE = re.compile(r"@Async(?:\s*\([^)]*\))?")
_IMPORT_LINE_RE = re.compile(r"^\s*import\s+")
_JDK_CHECKED_EX_RE = re.compile(
    r"\bthrows\b[^;{]*\b(?:IOException|SQLException|Exception|TimeoutException|InterruptedException|ParseException|GeneralSecurityException|MessagingException|ReflectiveOperationException)\b"
)
_PRIVATE_OR_FINAL_METHOD_RE = re.compile(r"\b(?:private|final)\b")
_CORS_WILDCARD_RE = re.compile(
    r'allowedOrigins\s*\(\s*"\*"\s*\)|@CrossOrigin\s*\([^)]*origins\s*=\s*"\*"'
)
_CORS_CREDENTIALS_RE = re.compile(
    r'allowCredentials\s*\(\s*true\s*\)|allowCredentials\s*=\s*"true"'
)
_CONTROLLER_ANN_RE = re.compile(r"@(?:RestController|Controller)\b")
_REPOSITORY_REF_RE = re.compile(r"\b[A-Z]\w*Repository\b")


def _parse_ignore_comment(comment_text: str) -> set[str] | None:
    m = _IGNORE_RE.search(comment_text)
    if not m:
        return None
    raw_ids = m.group(1)
    if not raw_ids or not raw_ids.strip():
        return {"*"}
    tokens = {tok.upper() for tok in _RULE_ID_TOKEN_RE.findall(raw_ids)}
    return tokens if tokens else {"*"}


def _sanitize_java_lines(lines: list[str]) -> tuple[list[str], list[str], dict[int, set[str]]]:
    """Strip Java comments, string/char literals, and text blocks while preserving line count.

    Returns (code_lines_no_strings, comment_stripped_lines_with_strings, ignores_by_line).
    """
    sanitized: list[str] = []
    comment_only: list[str] = []
    ignores: dict[int, set[str]] = {}
    in_block_comment = False
    in_text_block = False

    for line_no, line in enumerate(lines, start=1):
        out: list[str] = []
        raw_out: list[str] = []
        comment_chunks: list[str] = []
        i = 0
        n = len(line)
        in_str = False
        in_char = False

        while i < n:
            if in_block_comment:
                if line[i : i + 2] == "*/":
                    in_block_comment = False
                    i += 2
                else:
                    comment_chunks.append(line[i])
                    i += 1
                continue

            if in_text_block:
                if line[i] == "\\":
                    raw_out.append(line[i : i + 2])
                    i += 2
                elif line[i : i + 3] == '"""':
                    in_text_block = False
                    out.append('""')
                    raw_out.append('"""')
                    i += 3
                else:
                    raw_out.append(line[i])
                    i += 1
                continue

            if in_str:
                if line[i] == "\\":
                    raw_out.append(line[i : i + 2])
                    i += 2
                elif line[i] == '"':
                    in_str = False
                    out.append('"')
                    raw_out.append('"')
                    i += 1
                else:
                    raw_out.append(line[i])
                    i += 1
                continue

            if in_char:
                if line[i] == "\\":
                    raw_out.append(line[i : i + 2])
                    i += 2
                elif line[i] == "'":
                    in_char = False
                    out.append("'")
                    raw_out.append("'")
                    i += 1
                else:
                    raw_out.append(line[i])
                    i += 1
                continue

            if line[i : i + 2] == "//":
                comment_chunks.append(line[i + 2 :])
                break
            if line[i : i + 2] == "/*":
                in_block_comment = True
                i += 2
                continue
            if line[i : i + 3] == '"""':
                in_text_block = True
                out.append('""')
                raw_out.append('"""')
                i += 3
                continue
            if line[i] == '"':
                in_str = True
                out.append('"')
                raw_out.append('"')
                i += 1
                continue
            if line[i] == "'":
                in_char = True
                out.append("'")
                raw_out.append("'")
                i += 1
                continue

            out.append(line[i])
            raw_out.append(line[i])
            i += 1

        code_line = "".join(out)
        sanitized.append(code_line)
        comment_only.append("".join(raw_out))

        if comment_chunks:
            parsed = _parse_ignore_comment(" ".join(comment_chunks))
            if parsed:
                ignores.setdefault(line_no, set()).update(parsed)
                if not code_line.strip():
                    ignores.setdefault(line_no + 1, set()).update(parsed)

    return sanitized, comment_only, ignores


def _is_ignored(ignores: dict[int, set[str]], line_no: int, rule_id: str) -> bool:
    line_ignores = ignores.get(line_no)
    if not line_ignores:
        return False
    return "*" in line_ignores or rule_id.upper() in line_ignores


def _is_test_java_file(java_path: Path) -> bool:
    parts_lower = [p.lower() for p in java_path.parts]
    for i in range(len(parts_lower) - 1):
        if parts_lower[i] == "src" and parts_lower[i + 1] == "test":
            return True
    stem = java_path.stem
    return stem.endswith(("Test", "Tests", "IT"))


def _is_rule_active_by_config(rule_id: str, in_prod_profile: bool, config: MjgConfig) -> bool:
    rid = rule_id.upper()
    if rid in config.disabled_rules:
        return False
    if config.profile == "prod" and not in_prod_profile:
        return False
    return True


def _effective_severity(rule_id: str, default_severity: str, config: MjgConfig) -> str:
    return config.severity_overrides.get(rule_id.upper(), default_severity)


def _looks_like_field_decl(stmt: str) -> bool:
    """Return True if a Java member declaration line looks like a field (not a constructor/method)."""
    stripped = stmt.strip()
    if not stripped or stripped.startswith("@"):
        return False
    paren_idx = stripped.find("(")
    semi_idx = stripped.find(";")
    eq_idx = stripped.find("=")
    term_candidates = [idx for idx in (semi_idx, eq_idx) if idx != -1]
    if paren_idx != -1:
        if not term_candidates or paren_idx < min(term_candidates):
            return False
    if re.search(r"\b(?:class|interface|record|enum)\b", stripped):
        return False
    return bool(re.search(r"[A-Za-z_][\w<>\[\], ?]*\s+[A-Za-z_]\w*\s*(?:=|;|$)", stripped))


def _find_next_member_signature(code_lines: list[str], start_idx: int, inline_remainder: str) -> tuple[int, str] | None:
    """Find the method/class declaration line following an annotation."""
    if inline_remainder:
        return start_idx + 1, inline_remainder
    j = start_idx + 1
    n = len(code_lines)
    while j < n:
        nxt = code_lines[j].strip()
        if not nxt or nxt.startswith("@"):
            j += 1
            continue
        return j + 1, nxt
    return None


def _scan_autowired_field_injection(
    java_path: Path,
    raw_lines: list[str],
    code_lines: list[str],
    ignores: dict[int, set[str]],
    rule: Rule,
    config: MjgConfig,
) -> list[Finding]:
    if _is_test_java_file(java_path):
        return []

    findings: list[Finding] = []
    sev = _effective_severity(rule.rule_id, rule.severity, config)
    n = len(code_lines)
    for idx in range(n):
        line_no = idx + 1
        code_line = code_lines[idx]
        m = _AUTOWIRED_RE.search(code_line)
        if not m or _is_ignored(ignores, line_no, rule.rule_id):
            continue

        remainder = code_line[m.end() :].strip()
        is_field = False
        if remainder:
            is_field = _looks_like_field_decl(remainder)
        else:
            j = idx + 1
            while j < n:
                nxt = code_lines[j].strip()
                if not nxt or nxt.startswith("@"):
                    j += 1
                    continue
                is_field = _looks_like_field_decl(nxt)
                break

        if is_field:
            findings.append(
                Finding(
                    rule_id=rule.rule_id,
                    severity=sev,
                    caught_by_javac=rule.caught_by_javac,
                    file=str(java_path),
                    line=line_no,
                    legacy_snippet=raw_lines[idx].strip(),
                    message=rule.message,
                    modern_replacement=rule.modern_replacement,
                )
            )
    return findings


def _scan_aop_method_traps(
    java_path: Path,
    raw_lines: list[str],
    code_lines: list[str],
    ignores: dict[int, set[str]],
    config: MjgConfig,
) -> list[Finding]:
    """Detect TX-001 (@Transactional private/final), TX-002 (checked throws), and CONC-001 (@Async private/final)."""
    findings: list[Finding] = []
    check_tx1 = _is_rule_active_by_config("TX-001", True, config)
    check_tx2 = _is_rule_active_by_config("TX-002", True, config)
    check_conc1 = _is_rule_active_by_config("CONC-001", True, config)
    if not (check_tx1 or check_tx2 or check_conc1):
        return findings

    for idx, code_line in enumerate(code_lines):
        line_no = idx + 1

        # @Transactional checks
        m_tx = _TRANSACTIONAL_RE.search(code_line)
        if m_tx and (check_tx1 or check_tx2):
            ann_args = m_tx.group(1) or ""
            remainder = code_line[m_tx.end() :].strip()
            sig_info = _find_next_member_signature(code_lines, idx, remainder)
            if sig_info is not None:
                sig_line_no, sig = sig_info
                is_method = "(" in sig and not re.search(r"\b(?:class|interface|record|enum)\b", sig)
                if is_method:
                    if (
                        check_tx1
                        and _PRIVATE_OR_FINAL_METHOD_RE.search(sig)
                        and not _is_ignored(ignores, line_no, "TX-001")
                        and not _is_ignored(ignores, sig_line_no, "TX-001")
                    ):
                        findings.append(
                            Finding(
                                rule_id="TX-001",
                                severity=_effective_severity("TX-001", "error", config),
                                caught_by_javac="no",
                                file=str(java_path),
                                line=sig_line_no,
                                legacy_snippet=raw_lines[sig_line_no - 1].strip(),
                                message="@Transactional on a private or final method is silently ignored by Spring AOP proxies.",
                                modern_replacement="Make the transactional method package-private/public (non-final), or move it to another Spring bean.",
                            )
                        )

                    if (
                        check_tx2
                        and "rollbackFor" not in ann_args
                        and _JDK_CHECKED_EX_RE.search(sig)
                        and not _is_ignored(ignores, line_no, "TX-002")
                        and not _is_ignored(ignores, sig_line_no, "TX-002")
                    ):
                        findings.append(
                            Finding(
                                rule_id="TX-002",
                                severity=_effective_severity("TX-002", "warning", config),
                                caught_by_javac="no",
                                file=str(java_path),
                                line=sig_line_no,
                                legacy_snippet=raw_lines[sig_line_no - 1].strip(),
                                message="@Transactional does not roll back on checked exceptions unless rollbackFor is specified.",
                                modern_replacement="Add @Transactional(rollbackFor = Exception.class) or wrap the checked exception in a RuntimeException.",
                            )
                        )

        # @Async check
        m_async = _ASYNC_RE.search(code_line)
        if m_async and check_conc1:
            remainder = code_line[m_async.end() :].strip()
            sig_info = _find_next_member_signature(code_lines, idx, remainder)
            if sig_info is not None:
                sig_line_no, sig = sig_info
                is_method = "(" in sig and not re.search(r"\b(?:class|interface|record|enum)\b", sig)
                if (
                    is_method
                    and _PRIVATE_OR_FINAL_METHOD_RE.search(sig)
                    and not _is_ignored(ignores, line_no, "CONC-001")
                    and not _is_ignored(ignores, sig_line_no, "CONC-001")
                ):
                    findings.append(
                        Finding(
                            rule_id="CONC-001",
                            severity=_effective_severity("CONC-001", "error", config),
                            caught_by_javac="no",
                            file=str(java_path),
                            line=sig_line_no,
                            legacy_snippet=raw_lines[sig_line_no - 1].strip(),
                            message="@Async on a private or final method is silently bypassed by Spring AOP and runs synchronously.",
                            modern_replacement="Make the @Async method public (non-final) on a Spring bean invoked from another bean.",
                        )
                    )

    return findings


def _scan_entity_lombok_data(
    java_path: Path,
    raw_lines: list[str],
    code_lines: list[str],
    ignores: dict[int, set[str]],
    config: MjgConfig,
) -> list[Finding]:
    """Detect JPA-001: Lombok @Data combined with JPA @Entity on the same class."""
    if not _is_rule_active_by_config("JPA-001", True, config):
        return []

    findings: list[Finding] = []
    n = len(code_lines)
    i = 0
    while i < n:
        stripped = code_lines[i].strip()
        if not stripped.startswith("@"):
            i += 1
            continue
        block_start = i
        has_entity = False
        data_line: int | None = None
        while i < n:
            cur = code_lines[i].strip()
            if not cur:
                i += 1
                continue
            if cur.startswith("@"):
                if re.search(r"@Entity\b", cur):
                    has_entity = True
                if re.search(r"@Data\b", cur):
                    data_line = i + 1
                i += 1
                continue
            # First non-annotation line following the annotation block
            if re.search(r"\bclass\b", cur) and has_entity and data_line is not None:
                if not _is_ignored(ignores, data_line, "JPA-001") and not _is_ignored(ignores, i + 1, "JPA-001"):
                    findings.append(
                        Finding(
                            rule_id="JPA-001",
                            severity=_effective_severity("JPA-001", "error", config),
                            caught_by_javac="no",
                            file=str(java_path),
                            line=data_line,
                            legacy_snippet=raw_lines[data_line - 1].strip(),
                            message="Lombok @Data on a JPA @Entity triggers LAZY loading in equals/hashCode/toString and breaks Set identity.",
                            modern_replacement="Replace @Data with @Getter/@Setter (or explicit @EqualsAndHashCode(onlyExplicitlyIncluded = true) and @ToString(exclude = ...)).",
                        )
                    )
            break
        if i == block_start:
            i += 1
    return findings


def _scan_cors_misconfig(
    java_path: Path,
    raw_lines: list[str],
    comment_stripped_lines: list[str],
    ignores: dict[int, set[str]],
    config: MjgConfig,
) -> list[Finding]:
    """Detect SEC-002: CORS wildcard origin '*' combined with allowCredentials(true)."""
    if not _is_rule_active_by_config("SEC-002", True, config):
        return []

    joined = "\n".join(comment_stripped_lines)
    if not (_CORS_WILDCARD_RE.search(joined) and _CORS_CREDENTIALS_RE.search(joined)):
        return []

    findings: list[Finding] = []
    for idx, line in enumerate(comment_stripped_lines, start=1):
        if _CORS_WILDCARD_RE.search(line) and not _is_ignored(ignores, idx, "SEC-002"):
            findings.append(
                Finding(
                    rule_id="SEC-002",
                    severity=_effective_severity("SEC-002", "error", config),
                    caught_by_javac="no",
                    file=str(java_path),
                    line=idx,
                    legacy_snippet=raw_lines[idx - 1].strip(),
                    message='CORS wildcard allowedOrigins("*") combined with allowCredentials(true) fails at runtime in Spring Boot 2.4+/3.x.',
                    modern_replacement="Use explicit trusted origins or allowedOriginPatterns(...) when allowCredentials(true) is required.",
                )
            )
    return findings


def _scan_bidirectional_compat(
    java_path: Path,
    raw_lines: list[str],
    code_lines: list[str],
    comment_stripped_lines: list[str],
    ignores: dict[int, set[str]],
    profile: ProjectProfile,
    config: MjgConfig,
) -> list[Finding]:
    """Pillar 2: Flag unsupported future Java / Spring Boot APIs in explicitly detected older projects."""
    findings: list[Finding] = []
    java_ver = profile.java_version  # Only activate when explicitly detected!
    boot_ver = profile.spring_boot_version

    checks: list[tuple[str, bool, re.Pattern[str], bool, str, str]] = [
        (
            "COMPAT-001",
            boot_ver is not None and boot_ver < (3, 0, 0),
            re.compile(
                r"^\s*import\s+jakarta\.(persistence|validation|servlet|annotation|transaction|inject|mail|xml\.bind|ws\.rs)\."
            ),
            False,
            "jakarta.* EE import is not supported in Spring Boot 2.x.",
            "Use javax.* imports on Spring Boot 2.x (upgrade to Spring Boot 3.x before migrating to jakarta.*).",
        ),
        (
            "COMPAT-002",
            boot_ver is not None and boot_ver < (3, 2, 0),
            re.compile(r"\b(?:RestClient|@(?:Http|Get|Post|Put|Delete|Patch)Exchange)\b"),
            False,
            "RestClient / @HttpExchange requires Spring Boot 3.2+ (Spring Framework 6.1+).",
            "Use WebClient or RestTemplate on Spring Boot < 3.2.",
        ),
        (
            "COMPAT-003",
            boot_ver is not None and boot_ver < (3, 4, 0),
            re.compile(
                r"org\.springframework\.test\.context\.bean\.override\.mockito\.Mockito(?:Spy)?Bean|@Mockito(?:Spy)?Bean\b"
            ),
            False,
            "@MockitoBean / @MockitoSpyBean requires Spring Boot 3.4+ (Spring Framework 6.2+).",
            "Use @MockBean / @SpyBean on Spring Boot < 3.4.",
        ),
        (
            "COMPAT-004",
            java_ver is not None and java_ver < 21,
            re.compile(
                r"Executors\.newVirtualThreadPerTaskExecutor\s*\(|Thread\.ofVirtual\s*\(|Thread\.startVirtualThread\s*\(|\bSequenced(?:Collection|Set|Map)\b"
            ),
            False,
            f"Java 21+ Virtual Threads / SequencedCollection API used in a Java {java_ver} project.",
            f"Use Java {java_ver}-compatible ExecutorService / standard Collection APIs.",
        ),
        (
            "COMPAT-005",
            java_ver is not None and java_ver < 16,
            re.compile(r"\b(?:public|protected|private)?\s*record\s+[A-Z]\w*\s*\("),
            False,
            f"Java 16+ record syntax used in a Java {java_ver} project.",
            f"Use an immutable class (or Lombok @Value) on Java {java_ver}.",
        ),
        (
            "COMPAT-005",
            java_ver is not None and java_ver < 17,
            re.compile(r"\bsealed\s+(?:class|interface)\b"),
            False,
            f"Java 17+ sealed class/interface syntax used in a Java {java_ver} project.",
            f"Use a standard class/interface hierarchy on Java {java_ver}.",
        ),
        (
            "COMPAT-006",
            java_ver is not None and java_ver < 15,
            re.compile(r'"\s*\.\s*formatted\s*\('),
            True,
            f"Java 15+ String.formatted() used in a Java {java_ver} project.",
            f"Use String.format(...) on Java {java_ver}.",
        ),
        (
            "COMPAT-006",
            java_ver is not None and java_ver < 16,
            re.compile(r"\.stream\s*\(\s*\).*\.toList\s*\(\s*\)"),
            False,
            f"Java 16+ Stream.toList() used in a Java {java_ver} project.",
            f"Use .collect(Collectors.toList()) on Java {java_ver}.",
        ),
    ]

    active_checks = [
        c for c in checks if c[1] and _is_rule_active_by_config(c[0], True, config)
    ]
    if not active_checks:
        return findings

    for idx in range(len(code_lines)):
        line_no = idx + 1
        c_line = code_lines[idx]
        r_line = comment_stripped_lines[idx]
        if not c_line.strip():
            continue
        for rule_id, _, pat, use_raw, msg, repl in active_checks:
            if _is_ignored(ignores, line_no, rule_id):
                continue
            target_text = r_line if use_raw else c_line
            if pat.search(target_text):
                findings.append(
                    Finding(
                        rule_id=rule_id,
                        severity=_effective_severity(rule_id, "error", config),
                        caught_by_javac="compile-error",
                        file=str(java_path),
                        line=line_no,
                        legacy_snippet=raw_lines[idx].strip(),
                        message=msg,
                        modern_replacement=repl,
                    )
                )
    return findings


def _scan_controller_repository_arch(
    java_path: Path,
    raw_lines: list[str],
    code_lines: list[str],
    ignores: dict[int, set[str]],
    config: MjgConfig,
) -> list[Finding]:
    """Pillar 3 (ARCH-001): Block @Controller / @RestController classes from injecting *Repository directly."""
    if not config.forbid_controller_repository or _is_test_java_file(java_path):
        return []
    if not _is_rule_active_by_config("ARCH-001", True, config):
        return []

    joined = "\n".join(code_lines)
    if not _CONTROLLER_ANN_RE.search(joined):
        return []

    findings: list[Finding] = []
    for idx, code_line in enumerate(code_lines, start=1):
        if _IMPORT_LINE_RE.match(code_line):
            continue
        if _is_ignored(ignores, idx, "ARCH-001"):
            continue
        if _REPOSITORY_REF_RE.search(code_line):
            findings.append(
                Finding(
                    rule_id="ARCH-001",
                    severity=_effective_severity("ARCH-001", "warning", config),
                    caught_by_javac="no",
                    file=str(java_path),
                    line=idx,
                    legacy_snippet=raw_lines[idx - 1].strip(),
                    message="Controller directly references a *Repository, bypassing the @Service layer.",
                    modern_replacement="Delegate data access to a @Service bean and inject the service into the controller.",
                )
            )
    return findings


def _scan_custom_rules(
    file_path: Path,
    raw_lines: list[str],
    scan_lines: list[str],
    ignores: dict[int, set[str]],
    config: MjgConfig,
) -> list[Finding]:
    if not config.custom_rules:
        return []
    findings: list[Finding] = []
    for crule in config.custom_rules:
        if not _is_rule_active_by_config(crule.rule_id, True, config):
            continue
        if not any(fnmatch.fnmatch(file_path.name, g) for g in crule.file_globs):
            continue
        sev = _effective_severity(crule.rule_id, crule.severity, config)
        for idx, line in enumerate(scan_lines, start=1):
            if _is_ignored(ignores, idx, crule.rule_id):
                continue
            if crule.pattern.search(line):
                findings.append(
                    Finding(
                        rule_id=crule.rule_id,
                        severity=sev,
                        caught_by_javac="no",
                        file=str(file_path),
                        line=idx,
                        legacy_snippet=raw_lines[idx - 1].strip(),
                        message=crule.message,
                        modern_replacement=crule.modern_replacement,
                    )
                )
    return findings


def _rule_enabled(rule: Rule, profile: ProjectProfile, config: MjgConfig) -> bool:
    if not _is_rule_active_by_config(rule.rule_id, rule.in_prod_profile, config):
        return False
    if rule.require_webflux and not profile.uses_webflux:
        return False
    if profile.effective_java < rule.min_java:
        return False
    if rule.min_boot is not None:
        if profile.effective_boot is None or profile.effective_boot < rule.min_boot:
            return False
    return True


def scan_file(java_path: Path, profile: ProjectProfile, config: MjgConfig | None = None) -> list[Finding]:
    """Scan a single .java file against version-gated, production-footgun, compat, and team rules."""
    cfg = config if config is not None else MjgConfig()
    findings: list[Finding] = []
    raw_lines = java_path.read_text(encoding="utf-8", errors="replace").splitlines()
    code_lines, comment_stripped_lines, ignores = _sanitize_java_lines(raw_lines)
    is_test = _is_test_java_file(java_path)

    active_line_rules: list[Rule] = []
    active_multiline_rules: list[Rule] = []
    autowired_rule: Rule | None = None

    for rule in RULES:
        if not _rule_enabled(rule, profile, cfg):
            continue
        if rule.skip_tests and is_test:
            continue
        if rule.rule_id == "BOOT-004":
            autowired_rule = rule
        elif rule.multiline:
            active_multiline_rules.append(rule)
        else:
            active_line_rules.append(rule)

    # 1. Line-by-line rules
    for idx in range(len(code_lines)):
        line_no = idx + 1
        code_line = code_lines[idx]
        if not code_line.strip():
            continue
        raw_str_line = comment_stripped_lines[idx]
        is_import = bool(_IMPORT_LINE_RE.match(code_line))
        for rule in active_line_rules:
            if rule.skip_imports and is_import:
                continue
            if _is_ignored(ignores, line_no, rule.rule_id):
                continue
            target_line = raw_str_line if rule.use_raw_strings else code_line
            if rule.pattern.search(target_line):
                findings.append(
                    Finding(
                        rule_id=rule.rule_id,
                        severity=_effective_severity(rule.rule_id, rule.severity, cfg),
                        caught_by_javac=rule.caught_by_javac,
                        file=str(java_path),
                        line=line_no,
                        legacy_snippet=raw_lines[idx].strip(),
                        message=rule.message,
                        modern_replacement=rule.modern_replacement,
                    )
                )

    # 2. Smart @Autowired field injection rule (BOOT-004)
    if autowired_rule is not None:
        findings.extend(_scan_autowired_field_injection(java_path, raw_lines, code_lines, ignores, autowired_rule, cfg))

    # 3. Multiline rules (e.g. BOOT-006 multiline .csrf()\n.disable())
    if active_multiline_rules:
        joined = "\n".join(code_lines)
        for rule in active_multiline_rules:
            sev = _effective_severity(rule.rule_id, rule.severity, cfg)
            for match in rule.pattern.finditer(joined):
                start_line = joined.count("\n", 0, match.start()) + 1
                end_line = joined.count("\n", 0, match.end()) + 1
                if _is_ignored(ignores, start_line, rule.rule_id) or _is_ignored(ignores, end_line, rule.rule_id):
                    continue
                snippet = " ".join(raw_lines[ln - 1].strip() for ln in range(start_line, end_line + 1))
                findings.append(
                    Finding(
                        rule_id=rule.rule_id,
                        severity=sev,
                        caught_by_javac=rule.caught_by_javac,
                        file=str(java_path),
                        line=start_line,
                        legacy_snippet=snippet,
                        message=rule.message,
                        modern_replacement=rule.modern_replacement,
                    )
                )

    # 4. Pillar 1 structural rules (AOP traps, JPA @Entity+@Data, CORS misconfig)
    findings.extend(_scan_aop_method_traps(java_path, raw_lines, code_lines, ignores, cfg))
    findings.extend(_scan_entity_lombok_data(java_path, raw_lines, code_lines, ignores, cfg))
    findings.extend(_scan_cors_misconfig(java_path, raw_lines, comment_stripped_lines, ignores, cfg))

    # 5. Pillar 2 bidirectional version compatibility guards (COMPAT-001..006)
    findings.extend(_scan_bidirectional_compat(java_path, raw_lines, code_lines, comment_stripped_lines, ignores, profile, cfg))

    # 6. Pillar 3 architecture & custom rules
    findings.extend(_scan_controller_repository_arch(java_path, raw_lines, code_lines, ignores, cfg))
    findings.extend(_scan_custom_rules(java_path, raw_lines, code_lines, ignores, cfg))

    findings.sort(key=lambda f: (f.line, f.rule_id))
    return findings


def _is_build_config_file(path: Path) -> bool:
    return path.name in {"pom.xml", "build.gradle", "build.gradle.kts", "libs.versions.toml"}


def _is_dockerfile(path: Path) -> bool:
    name = path.name
    return name == "Dockerfile" or name.startswith("Dockerfile.") or name.endswith(".Dockerfile")


def _is_spring_app_config(path: Path) -> bool:
    name = path.name.lower()
    if not (name.startswith("application") and (name.endswith(".yml") or name.endswith(".yaml") or name.endswith(".properties"))):
        return False
    return True


def _is_non_prod_config_path(path: Path) -> bool:
    parts_lower = [p.lower() for p in path.parts]
    for i in range(len(parts_lower) - 1):
        if parts_lower[i] == "src" and parts_lower[i + 1] == "test":
            return True
    stem = path.stem.lower()
    return any(tag in stem for tag in ("-test", "-local", "-dev"))


def _config_line_ignored(raw_lines: list[str], idx: int, rule_id: str) -> bool:
    candidates = [raw_lines[idx - 1]]
    if idx > 1:
        prev = raw_lines[idx - 2].lstrip()
        if prev.startswith(("#", "<!--")):
            candidates.append(prev)
    for text in candidates:
        if "mjg:ignore" in text.lower():
            parsed = _parse_ignore_comment(text)
            if parsed and ("*" in parsed or rule_id.upper() in parsed):
                return True
    return False


def scan_config_file(
    config_path: Path,
    profile: ProjectProfile,
    config: MjgConfig | None = None,
) -> list[Finding]:
    """Scan build files, Dockerfiles, and Spring application.yml/.properties for Boot issues."""
    cfg = config if config is not None else MjgConfig()
    findings: list[Finding] = []
    raw_lines = config_path.read_text(encoding="utf-8", errors="replace").splitlines()
    boot_ver = profile.effective_boot

    # BOOT-009: Spring Cloud Sleuth removed/incompatible in Spring Boot 3.0+
    if (
        _is_build_config_file(config_path)
        and boot_ver is not None
        and boot_ver >= (3, 0, 0)
        and _is_rule_active_by_config("BOOT-009", True, cfg)
    ):
        for idx, line in enumerate(raw_lines, start=1):
            if _config_line_ignored(raw_lines, idx, "BOOT-009"):
                continue
            if "spring-cloud-starter-sleuth" in line or "spring-cloud-sleuth" in line:
                findings.append(
                    Finding(
                        rule_id="BOOT-009",
                        severity=_effective_severity("BOOT-009", "error", cfg),
                        caught_by_javac="no",
                        file=str(config_path),
                        line=idx,
                        legacy_snippet=line.strip(),
                        message="Spring Cloud Sleuth is not compatible with Spring Boot 3.x+.",
                        modern_replacement="Migrate to Micrometer Tracing + OpenTelemetry OTLP (micrometer-tracing-bridge-otel, opentelemetry-exporter-otlp).",
                    )
                )

    # BOOT-010: Naive fat-JAR `java -jar` in Dockerfile on Spring Boot 3.3+
    if (
        _is_dockerfile(config_path)
        and boot_ver is not None
        and boot_ver >= (3, 3, 0)
        and _is_rule_active_by_config("BOOT-010", False, cfg)
    ):
        full_text = "\n".join(raw_lines)
        has_modern_layout = any(
            marker in full_text
            for marker in ("-Djarmode=tools", "-Djarmode=layertools", "SharedArchiveFile", "extract")
        )
        if not has_modern_layout:
            fat_jar_re = re.compile(r"""^\s*(?:ENTRYPOINT|CMD)\b.*java.*[\s"']-jar\b.*\.jar""", re.IGNORECASE)
            for idx, line in enumerate(raw_lines, start=1):
                if line.lstrip().startswith("#") or _config_line_ignored(raw_lines, idx, "BOOT-010"):
                    continue
                if fat_jar_re.search(line):
                    findings.append(
                        Finding(
                            rule_id="BOOT-010",
                            severity=_effective_severity("BOOT-010", "info", cfg),
                            caught_by_javac="no",
                            file=str(config_path),
                            line=idx,
                            legacy_snippet=line.strip(),
                            message="Running an unextracted fat JAR directly in a Spring Boot 3.3+ container slows image layers and startup.",
                            modern_replacement="Use `java -Djarmode=tools -jar app.jar extract` (extracted layout), Cloud Native Buildpacks (spring-boot:build-image), or AppCDS.",
                        )
                    )

    # Spring application*.yml/.yaml/.properties production footguns (CFG-001, CFG-002, CFG-003)
    if _is_spring_app_config(config_path):
        full_text = "\n".join(raw_lines)
        is_non_prod = _is_non_prod_config_path(config_path)
        is_test_dir = any(
            config_path.parts[i].lower() == "src" and config_path.parts[i + 1].lower() == "test"
            for i in range(len(config_path.parts) - 1)
        )
        has_actuator_context = "management" in full_text and "exposure" in full_text

        for idx, line in enumerate(raw_lines, start=1):
            stripped = line.lstrip()
            if not stripped or stripped.startswith("#"):
                continue

            # CFG-001: Actuator wildcard exposure
            if (
                not is_non_prod
                and _is_rule_active_by_config("CFG-001", True, cfg)
                and not _config_line_ignored(raw_lines, idx, "CFG-001")
            ):
                if re.search(r"management\.endpoints\.web\.exposure\.include\s*[:=]\s*[^\n#]*\*", line) or (
                    has_actuator_context and re.search(r"^\s*include\s*:\s*['\"]?\*['\"]?(?:\s|$|#)", line)
                ):
                    findings.append(
                        Finding(
                            rule_id="CFG-001",
                            severity=_effective_severity("CFG-001", "error", cfg),
                            caught_by_javac="no",
                            file=str(config_path),
                            line=idx,
                            legacy_snippet=stripped,
                            message='Exposing all Actuator endpoints via "*" leaks sensitive endpoints like /actuator/env and /heapdump.',
                            modern_replacement="Explicitly allowlist only required endpoints (e.g., health, info, prometheus).",
                        )
                    )

            # CFG-002: Dangerous ddl-auto in production config
            if (
                not is_non_prod
                and _is_rule_active_by_config("CFG-002", True, cfg)
                and not _config_line_ignored(raw_lines, idx, "CFG-002")
                and re.search(r"ddl-auto\s*[:=]\s*['\"]?(?:update|create|create-drop)['\"]?(?:\s|$|#)", line, re.IGNORECASE)
            ):
                findings.append(
                    Finding(
                        rule_id="CFG-002",
                        severity=_effective_severity("CFG-002", "error", cfg),
                        caught_by_javac="no",
                        file=str(config_path),
                        line=idx,
                        legacy_snippet=stripped,
                        message="Hibernate ddl-auto set to update/create/create-drop in production config risks schema corruption or data loss.",
                        modern_replacement="Use ddl-auto: validate (or none) with Flyway/Liquibase migrations.",
                    )
                )

            # CFG-003: Explicit open-in-view: true
            if (
                not is_test_dir
                and _is_rule_active_by_config("CFG-003", True, cfg)
                and not _config_line_ignored(raw_lines, idx, "CFG-003")
                and re.search(r"open-in-view\s*[:=]\s*['\"]?true['\"]?(?:\s|$|#)", line, re.IGNORECASE)
            ):
                findings.append(
                    Finding(
                        rule_id="CFG-003",
                        severity=_effective_severity("CFG-003", "warning", cfg),
                        caught_by_javac="no",
                        file=str(config_path),
                        line=idx,
                        legacy_snippet=stripped,
                        message="spring.jpa.open-in-view=true holds DB connections open across the entire HTTP request lifecycle.",
                        modern_replacement="Set spring.jpa.open-in-view: false and fetch required associations explicitly inside @Transactional services.",
                    )
                )

    # Custom rules matching non-Java config files
    if cfg.custom_rules:
        findings.extend(_scan_custom_rules(config_path, raw_lines, raw_lines, {}, cfg))

    return findings


def scan_target(target: Path, profile: ProjectProfile, config: MjgConfig | None = None) -> list[Finding]:
    """Scan a single file or recursively scan Java, build, Dockerfile, and Spring config files."""
    cfg = config if config is not None else MjgConfig()
    if target.is_file():
        if target.suffix == ".java":
            return scan_file(target, profile, cfg)
        if _is_build_config_file(target) or _is_dockerfile(target) or _is_spring_app_config(target):
            return scan_config_file(target, profile, cfg)
        return []

    results: list[Finding] = []
    skip_dirs = {"target", "build", ".gradle", ".git"}

    for java_file in sorted(target.rglob("*.java")):
        if any(part in skip_dirs for part in java_file.parts):
            continue
        results.extend(scan_file(java_file, profile, cfg))

    seen_configs: set[Path] = set()
    config_patterns = (
        "application*.yml",
        "application*.yaml",
        "application*.properties",
    )
    if profile.effective_boot is not None:
        config_patterns = (
            "pom.xml",
            "build.gradle",
            "build.gradle.kts",
            "libs.versions.toml",
            "Dockerfile",
            "Dockerfile.*",
            "*.Dockerfile",
            *config_patterns,
        )

    for pattern in config_patterns:
        for cfg_file in sorted(target.rglob(pattern)):
            if cfg_file in seen_configs or not cfg_file.is_file():
                continue
            if any(part in skip_dirs for part in cfg_file.parts):
                continue
            seen_configs.add(cfg_file)
            results.extend(scan_config_file(cfg_file, profile, cfg))

    return results
