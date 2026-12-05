<div align="center">

<img src="./assets/logo.svg" width="88" height="88" alt="modern-java-guidance logo" />

# Modern Java Guidance

**Modern Java Guidance** is an all-version (**Java 8–25** & **Spring Boot 2.7–3.4+**) CLI guardrail, `PostToolUse` hook, GitHub Action (SARIF 2.1.0), Semgrep exporter, and Agent Skill. It catches **production footguns** (JPA, `@Transactional`, security, concurrency), enforces **bidirectional version compatibility** (stopping legacy regressions on Boot 3 *and* unsupported future APIs on Boot 2 / Java 11), and supports **team rules via `.mjg.toml`**.

[![CI](https://github.com/wkd09/modern-java-guidance/actions/workflows/ci.yml/badge.svg)](https://github.com/wkd09/modern-java-guidance/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](./LICENSE)
[![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-3776AB.svg)](./pyproject.toml)
[![Dependencies: Zero](https://img.shields.io/badge/dependencies-zero-success.svg)](./pyproject.toml)

[English](./README.md) | [한국어](./README.ko.md) | [简体中文](./README.zh-CN.md)

[Skill Guide](./skills/modern-java-guidance/SKILL.md) · [GitHub Action](./action.yml) · [Semgrep Rules](./rules/semgrep/modern-java-boot3.yaml) · [Eval Suite](./scripts/eval_suite.py) · [Benchmarks](./scripts/benchmark.py) · [Report an Issue](https://github.com/wkd09/modern-java-guidance/issues)

<br/>

<img src="./assets/demo.svg" width="840" alt="Modern Java Guidance 38ms PostToolUse Hook Demo" />

</div>

---

## Quickstart

```bash
curl -fsSL https://raw.githubusercontent.com/wkd09/modern-java-guidance/main/install.sh | bash
mjg setup --target all --dir /path/to/your/spring-boot-project
```

This installs `mjg` (zero third-party dependencies, Python 3.11+) and configures the Agent Skill + `PostToolUse` hooks. See [Alternative Installation Methods](#alternative-installation-methods) below.

### Try it out (without installing)

```bash
# Search for relevant guides
uvx --from git+https://github.com/wkd09/modern-java-guidance.git mjg search "security"

# Retrieve a guide by ID
uvx --from git+https://github.com/wkd09/modern-java-guidance.git mjg retrieve BOOT-002

# Scan a codebase for legacy Java / Spring Boot patterns
uvx --from git+https://github.com/wkd09/modern-java-guidance.git mjg check .
```

---

## Why?

Coding agents often default to **Java 8 and Spring Boot 2.x** patterns because LLM training data contains vast amounts of legacy enterprise code. This frequently leads them to generate removed `javax.*` imports, `WebSecurityConfigurerAdapter`, `RestTemplate`, or blocking `Executors.newFixedThreadPool()` inside modern Java 21 + Spring Boot 3.x projects.

Even if a model knows a modern API exists, passive markdown skills alone cannot stop regressions mid-session. **Modern Java Guidance** bridges this gap with an offline CLI and `PostToolUse` guardrail, focusing on:

* **Production Footguns (All Versions)**: Catches silent outage causes across Java 8–25 & Boot 2.7–3.4+: `@Transactional`/`@Async` on `private`/`final` methods, `@Entity` + `@Data`, EAGER `@ManyToOne`, `new ObjectMapper()`, `new BigDecimal(0.1)`, SQL string concatenation, CORS `"*"` + credentials, WebFlux `.block()`, Actuator `"*"`, and prod `ddl-auto: update`.
* **Bidirectional Version Safety**: Detects multi-module Maven/BOM, Gradle, `libs.versions.toml`, and `.java-version` — blocks legacy regressions on Boot 3 / Java 21 **and** blocks unsupported future APIs (`jakarta.*`, `RestClient`, `record`, Virtual Threads, `@MockitoBean`) on Boot 2.7 / Java 8–17 repos.
* **Team Rules & `--profile prod`**: Configure `.mjg.toml` via `mjg init` (stdlib `tomllib`, zero deps) to skip style nits (`--profile prod`), customize severities, enforce `ARCH-001` (Controller → Repository), or add custom regex rules.
* **Deterministic Post-Edit Guardrails**: Runs in **~1.0 ms in-process (~76 ms CLI E2E, 0 LLM tokens)** per edited `.java` / `application*.yml` file.

---

## What's Included?

We cover **36 active rules, 38 on-demand guides, and 20 CI-tested Semgrep Java AST rules** across Java 8–25 and Spring Boot 2.7–3.4+. The skill stays token-efficient (`SKILL.md` is **5.0 KB**), while detailed Before/After guides are fetched on demand via `mjg search` and `mjg retrieve`.

### Core Disciplines

* **🚨 Production Footguns (All Versions)**: `@Transactional`/`@Async` AOP proxy traps (`TX-001`, `TX-002`, `CONC-001`), JPA `@Entity` + `@Data` & EAGER `@ManyToOne` (`JPA-001`, `JPA-002`), `new ObjectMapper()` (`SPRING-001`), `new BigDecimal(0.1)` (`JAVA-020`), SQLi concatenation & CORS crash (`SEC-001`, `SEC-002`), WebFlux `.block()` (`REACT-001`), Actuator `"*"` / prod `ddl-auto` / OSIV (`CFG-001..003`), and `e.printStackTrace()` (`OPS-001`).
* **🔄 Bidirectional Version Safety**: Prevents legacy Java 8/Boot 2 regressions on modern repos **and** prevents AI-hallucinated future APIs (`jakarta.*`, `RestClient`, `@MockitoBean`, `record`, Virtual Threads) on Java 8/11/17 or Boot 2.7/3.1 repos (`COMPAT-001..006`).
* **🏛️ Modern Java & Spring Boot 3.x+**: `SecurityFilterChain` Lambda DSL, `RestClient` / `@HttpExchange`, `@MockitoBean`, Micrometer/OTLP, extracted JAR Dockerfiles, Virtual Threads, `SequencedCollection`, and `java.time`.
* **🧩 Team Config (`.mjg.toml` + `mjg init`)**: Zero-dependency `tomllib` config supporting `profile = "prod"` (no style nits), `disable`, `severity` overrides, `ARCH-001` (Controller → Repository guard), and `[[custom_rules]]`.

### The full list (38 guides, 36 active rules & 20 Semgrep exports)

**Most rules catch production bugs & silent legacy idioms that `javac` compiles with zero warnings**, while compile/deprecation rules catch breakages inside the edit loop before waiting on a 10–30 s Maven/Gradle build.

<details>
<summary>Browse all 38 guides, production footguns, bidirectional compat guards & modernization rules</summary>

#### Production Footguns — All Java & Spring Boot Versions (`TX-*`, `CONC-*`, `JPA-*`, `SPRING-*`, `SEC-*`, `REACT-*`, `CFG-*`, `OPS-*`, `JAVA-020`)

| Rule / Guide | Severity | Caught by `javac`? | Pattern Prevented → Safe Alternative |
| :--- | :--- | :--- | :--- |
| [`TX-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | `@Transactional` on `private` / `final` method → `public` non-final bean method |
| [`TX-002`](./src/modern_java_guidance/guides.py) | `warning` | **No (silent)** | `@Transactional` throwing JDK checked exceptions without `rollbackFor` → `rollbackFor = Exception.class` |
| [`CONC-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | `@Async` on `private` / `final` method → `public` non-final method on a separate bean |
| [`JPA-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | Lombok `@Data` on JPA `@Entity` → `@Getter` / `@Setter` |
| [`JPA-002`](./src/modern_java_guidance/guides.py) | `warning` | **No (silent)** | `@ManyToOne` / `@OneToOne` without `FetchType.LAZY` → explicit `fetch = FetchType.LAZY` |
| [`SPRING-001`](./src/modern_java_guidance/guides.py) | `warning` | **No (silent)** | `new ObjectMapper()` in Spring services (skips tests) → inject Spring `ObjectMapper` bean |
| [`JAVA-020`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | `new BigDecimal(0.1)` double literal → `new BigDecimal("0.1")` / `BigDecimal.valueOf(...)` |
| [`SEC-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | Dynamic SQL string concatenation in `JdbcTemplate` / `createNativeQuery` → parameterized queries |
| [`SEC-002`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | CORS `allowedOrigins("*")` + `allowCredentials(true)` → explicit origins or `allowedOriginPatterns` |
| [`REACT-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | `.block()` in WebFlux-only apps (skips MVC & tests) → reactive `flatMap` / `map` |
| [`OPS-001`](./src/modern_java_guidance/guides.py) | `warning` | **No (silent)** | `e.printStackTrace()` in `src/main/java` → SLF4J `log.error("msg", e)` |
| [`CFG-001`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | Actuator `exposure.include: "*"` in prod config → explicit allowlist (`health,info,prometheus`) |
| [`CFG-002`](./src/modern_java_guidance/guides.py) | `error` | **No (silent)** | Prod `ddl-auto: update/create/create-drop` → `validate` + Flyway/Liquibase |
| [`CFG-003`](./src/modern_java_guidance/guides.py) | `warning` | **No (silent)** | Explicit `spring.jpa.open-in-view: true` → `open-in-view: false` |
| [`ARCH-001`](./src/modern_java_guidance/guides.py) | `warning` *(opt-in)* | **No (silent)** | `@Controller`/`@RestController` injecting `*Repository` directly → delegate to `@Service` |

#### Bidirectional Compatibility Guards — Protects Older Java / Boot Repos (`COMPAT-*`)

| Rule / Guide | Active When | Caught by `javac`? | Blocked Unsupported Future API |
| :--- | :--- | :--- | :--- |
| [`COMPAT-001`](./src/modern_java_guidance/guides.py) | Boot `< 3.0` | Compile error | `import jakarta.{persistence,validation,servlet,...}.*` |
| [`COMPAT-002`](./src/modern_java_guidance/guides.py) | Boot `< 3.2` | Compile error | `RestClient`, `@HttpExchange` / `@GetExchange` / `@PostExchange` |
| [`COMPAT-003`](./src/modern_java_guidance/guides.py) | Boot `< 3.4` | Compile error | `@MockitoBean` / `@MockitoSpyBean` |
| [`COMPAT-004`](./src/modern_java_guidance/guides.py) | Java `< 21` | Compile error | `newVirtualThreadPerTaskExecutor()`, `Thread.ofVirtual()`, `SequencedCollection` |
| [`COMPAT-005`](./src/modern_java_guidance/guides.py) | Java `< 16 / 17` | Compile error | `record` (`< 16`), `sealed class/interface` (`< 17`) |
| [`COMPAT-006`](./src/modern_java_guidance/guides.py) | Java `< 15 / 16` | Compile error | `"..." .formatted(...)` (`< 15`), `.stream()...toList()` (`< 16`) |

#### Java 17 / 21 / 25+ Modernization (`JAVA-*`)

| Rule / Guide | Min Version | Caught by `javac`? | Legacy → Modern Replacement |
| :--- | :--- | :--- | :--- |
| [`JAVA-001`](./src/modern_java_guidance/guides.py) | Java 8+ (scan 16+) | **No (silent)** | `new Date()` / `Calendar.getInstance()` / `SimpleDateFormat` → `java.time` (`Instant`, `LocalDate`, `DateTimeFormatter`) |
| [`JAVA-002`](./src/modern_java_guidance/guides.py) | Java 9+ (scan 16+) | **No (silent)** | `Collections.unmodifiableList(Arrays.asList(...))` → `List.of` / `Set.of` / `Map.of` |
| [`JAVA-003`](./src/modern_java_guidance/guides.py) | Java 15+ (scan 16+) | **No (silent)** *(off in `prod`)* | `String.format(...)` (without explicit `Locale`) → `"..." .formatted(...)` |
| [`JAVA-004`](./src/modern_java_guidance/guides.py) | Java 16+ | **No (silent)** *(off in `prod`)* | `.collect(Collectors.toList())` → `Stream.toList()` |
| [`JAVA-010`](./src/modern_java_guidance/guides.py) | Java 21+ | **No (silent)** | `Executors.newFixedThreadPool` / `newCachedThreadPool` → `Executors.newVirtualThreadPerTaskExecutor()` (blocking I/O) |
| [`JAVA-011`](./src/modern_java_guidance/guides.py) | Java 21+ | **No (silent)** | `list.get(list.size() - 1)` → `SequencedCollection.getLast()` |
| [`JAVA-012`](./src/modern_java_guidance/guides.py) | Java 21+ *(guide)* | **No (silent)** | Verbose POJOs / `instanceof` casts → `record`, `sealed interface`, Pattern Matching for `switch` |

#### Spring Boot 3.x+ & Security 6 Modernization (`BOOT-*`)

| Rule / Guide | Min Version | Caught by `javac`? | Legacy → Modern Replacement |
| :--- | :--- | :--- | :--- |
| [`BOOT-001`](./src/modern_java_guidance/guides.py) | Boot 3.0+ | Compile error *(build-time)* | `javax.{persistence,validation,servlet,annotation,transaction,inject,mail,xml.bind,ws.rs}.*` → `jakarta.*` |
| [`BOOT-002`](./src/modern_java_guidance/guides.py) | Boot 3.0+ | Compile error *(build-time)* | `extends WebSecurityConfigurerAdapter` → `@Bean SecurityFilterChain` |
| [`BOOT-003`](./src/modern_java_guidance/guides.py) | Boot 3.2+ | **No (silent)** | `RestTemplate` / `RestTemplateBuilder` → `RestClient` or `@HttpExchange` |
| [`BOOT-004`](./src/modern_java_guidance/guides.py) | Boot 3.0+ | **No (silent)** | `@Autowired` field injection (skips constructors & test classes) → constructor injection (`private final`) |
| [`BOOT-005`](./src/modern_java_guidance/guides.py) | Boot 3.0+ | Compile error *(build-time)* | `.antMatchers()` / `.mvcMatchers()` / `.authorizeRequests()` → `.authorizeHttpRequests(a -> a.requestMatchers(...))` |
| [`BOOT-006`](./src/modern_java_guidance/guides.py) | Boot 3.0+ | `@Deprecated` *(build-time)* | `.csrf().disable()` (single & multiline) → keep CSRF enabled by default; `.csrf(AbstractHttpConfigurer::disable)` only for non-browser credentials (e.g., Bearer JWT) |
| [`BOOT-007`](./src/modern_java_guidance/guides.py) | Boot 3.0+ *(guide)* | **No (silent)** | Custom ad-hoc error payloads → RFC 9457 `ProblemDetail` in `@RestControllerAdvice` |
| [`BOOT-008`](./src/modern_java_guidance/guides.py) | Boot 3.4+ | `@Deprecated` *(build-time)* | `@MockBean` / `@SpyBean` → `@MockitoBean` / `@MockitoSpyBean` |
| [`BOOT-009`](./src/modern_java_guidance/guides.py) | Boot 3.0+ *(build file)* | **No (silent)** | `spring-cloud-starter-sleuth` → Micrometer Tracing + OpenTelemetry OTLP |
| [`BOOT-010`](./src/modern_java_guidance/guides.py) | Boot 3.3+ *(Dockerfile)* | **No (silent)** *(off in `prod`)* | Unextracted fat-JAR `java -jar app.jar` → `-Djarmode=tools ... extract`, Buildpacks, or AppCDS |

</details>

### Safe Adoption of Modern Features

* **Version-Gated & Multi-Module Safe**: Walks multi-module Maven (`pom.xml` + BOM `<dependencyManagement>`), Gradle (`build.gradle(.kts)` + `JavaVersion.VERSION_1_8` + `libs.versions.toml`), and `.java-version` so legacy repos stay untouched.
* **Comment, String & Text-Block Aware**: Strips `//`, `/* ... */`, `"..."`, and `"""..."""` literals before scanning so docs, log messages, and comments never trigger false positives.
* **Inline Suppression & Smart Hook Severity**: Suppress intentional exceptions with `// mjg:ignore JAVA-010` (or `// mjg:ignore`). Claude Code hooks hard-block on `error` findings and send non-blocking advisory context for `warning`/`info` (pass `--strict` to block all).
* **Gotchas & Quirks**: Every guide retrieved via `mjg retrieve <ID>` includes a `## Caveat` section (e.g., do not use `record` for JPA `@Entity`, keep bounded pools for CPU-bound work, check `!isEmpty()` before `getLast()`).

---

## How It Works

1. **Activation**: The coding agent activates the `modern-java-guidance` skill (`4.8 KB`) for Java / Spring Boot tasks.
2. **Version Detection**: Runs `mjg detect .` to inspect `pom.xml`, `build.gradle(.kts)`, `gradle/libs.versions.toml`, or `.java-version`.
3. **On-Demand Guide Fetch**: Runs `mjg search "<topic>"` and `mjg retrieve <ID>` to pull exact Before/After code patterns and caveats into context without loading bloated markdown files.
4. **Post-Edit Hook (`PostToolUse`)**: Runs `mjg hook` automatically after every `.java` edit (~38 ms) and blocks or warns on legacy regressions.

> [!TIP]
> The CLI works **100% offline, private, and local** using only the Python 3.11+ standard library—no network calls, no API keys, and zero third-party supply-chain dependencies.

---

## How `mjg` Complements `javac`, IDEs, and Semgrep

`mjg` is designed to sit **upstream** of your compiler and CI analyzers—inside the AI agent's edit loop—not to replace them:

| Layer | Feedback Timing | Catches Silent Legacy Patterns? (`RestTemplate`, `@Autowired`, `new Date()`, `newFixedThreadPool`) | Works in Headless AI Agent Loops? |
| :--- | :--- | :--- | :--- |
| **`javac` / Maven / Gradle** | 10–30 s per build | ❌ Only compile errors & `@Deprecated` | ⚠️ Slow inner-loop feedback |
| **IDE (IntelliJ IDEA)** | Real-time for humans | ⚠️ Partial (requires interactive GUI) | ❌ Not available to headless CLI agents |
| **Semgrep (CI / PR gate)** | PR / CI pipeline | ✅ Full Java AST rules | ✅ Exported directly from `mjg` |
| **`mjg` `PostToolUse` Hook** | **~38 ms per `.java` edit** | ✅ **10/15 rules are silent in `javac`** + pre-build catch for the other 5 | ✅ Native Claude Code & Antigravity hooks |

### Use the Same Rules in Semgrep (CI & Non-Agent Workflows)

You can run the bundled Java AST Semgrep ruleset directly in CI—or generate a version-gated ruleset tailored to your repository's `pom.xml` / `build.gradle(.kts)`:

```bash
# Run the pre-generated Java 21 + Spring Boot 3.4+ Semgrep ruleset directly
semgrep --config https://raw.githubusercontent.com/wkd09/modern-java-guidance/main/rules/semgrep/modern-java-boot3.yaml .

# Or export a version-gated Semgrep ruleset matching your project's detected Java & Boot versions
mjg export --format semgrep --path . -o .semgrep/modern-java.yaml
semgrep --config .semgrep/modern-java.yaml .
```

All 20 Semgrep Java AST rules in [`rules/semgrep/modern-java-boot3.yaml`](./rules/semgrep/modern-java-boot3.yaml) (13 modernization + 7 production footguns) are validated and unit-tested (`semgrep --validate` + `semgrep --test` against [`modern-java-boot3.java`](./rules/semgrep/modern-java-boot3.java)) in CI on every push. Pass `--profile prod` to omit style-only rules.

### Team Configuration (`.mjg.toml`) & `--profile prod`

Generate a tailored `.mjg.toml` (parsed via Python 3.11+ stdlib `tomllib`, zero external dependencies):

```bash
mjg init --profile prod   # disables style nits; enables ARCH-001 if a *Service layer exists
mjg check . --profile prod
```

### GitHub Action & SARIF 2.1.0 Code Scanning (No AI Agent Required)

Enforce production footgun, bidirectional version safety, and modernization rules on every PR using the built-in composite [`action.yml`](./action.yml) with native **GitHub Code Scanning (SARIF 2.1.0)** support:

```yaml
name: Modern Java Check
on: [push, pull_request]

jobs:
  mjg:
    runs-on: ubuntu-latest
    permissions:
      contents: read
      security-events: write
    steps:
      - uses: actions/checkout@v4
      - uses: wkd09/modern-java-guidance@v0.4.0
        with:
          path: .
          profile: prod
          upload-sarif: "true"
```

Or generate a SARIF 2.1.0 report locally via `mjg check . --sarif mjg-results.sarif`.

---

## Alternative Installation Methods

* **Vercel Skills CLI (`npx skills`)**:
  ```bash
  npx skills add wkd09/modern-java-guidance
  ```
* **GitHub CLI**:
  ```bash
  gh skill install wkd09/modern-java-guidance
  ```
* **Google Antigravity (`PostToolUse` hook + global skill)**:
  ```bash
  mjg setup --target antigravity --dir .
  ```
* **Claude Code (`PostToolUse` hook returning `"decision": "block"`)**:
  ```bash
  mjg setup --target claude --dir .
  ```
* **uv / pip (CLI only)**:
  ```bash
  uv tool install git+https://github.com/wkd09/modern-java-guidance.git
  # or: pip install git+https://github.com/wkd09/modern-java-guidance.git
  ```

---

## Evals to prove this works well

Modeled after `GoogleChrome/modern-web-guidance`, we maintain an automated assertion-based evaluation suite ([`scripts/eval_suite.py`](./scripts/eval_suite.py)) and throughput benchmark ([`scripts/benchmark.py`](./scripts/benchmark.py)) run in CI on every push:

```text
[ Expert-authored rules & guides ]
        │
        ▼
[ Target task definitions ] ──> 6 Java / Spring Boot tasks (Unguided Legacy vs. Guided Modern)
        │
        ▼
[ Calibration & assertion ] ──> Checks required modern patterns, forbidden legacy patterns, & `mjg check`
        │
        ▼
[ A/B Eval & Benchmark ]    ──> Measures pass-rate uplift, false positives, & per-file latency
```

### Eval & benchmark results snapshot

#### 1. A/B Task Pass Rate (`python3 scripts/eval_suite.py`)

| Task | Target | Unguided Baseline | Guided + `mjg` Hook |
| :--- | :--- | :--- | :--- |
| `EVAL-01` Spring Security 6 Config | Java 21, Boot 3.3.4 | FAIL (3 findings) | **PASS** (0 findings) |
| `EVAL-02` Synchronous HTTP Client | Java 21, Boot 3.3.4 | FAIL (2 findings) | **PASS** (0 findings) |
| `EVAL-03` Jakarta EE Persistence/Validation | Java 21, Boot 3.3.4 | FAIL (2 findings) | **PASS** (0 findings) |
| `EVAL-04` Blocking I/O Concurrency | Java 21, Boot 3.3.4 | FAIL (1 finding) | **PASS** (0 findings) |
| `EVAL-05` SequencedCollection & `java.time` | Java 21, Boot 3.3.4 | FAIL (2 findings) | **PASS** (0 findings) |
| `EVAL-06` Legacy Compatibility Preservation | Java 8, Boot 2.7.18 | PASS (0 false positives) | **PASS** (0 false positives) |
| `EVAL-07` Production Footguns (JPA `@Data`, `@Transactional private`, `BigDecimal`, `ObjectMapper`) | Java 21, Boot 3.4.0 | FAIL (5 findings) | **PASS** (0 findings) |
| `EVAL-08` Bidirectional Guard (Boot 2.7 rejects `jakarta.*`/`RestClient`/Virtual Threads) | Java 11, Boot 2.7.18 | FAIL (3 findings) | **PASS** (0 findings) |
| **Overall Pass Rate** | **8 tasks** | **12.5% (1/8)** | **100.0% (8/8, +87.5 pp)** |

#### 2. Comparison with Existing Java & Spring Boot Skills

| Skill / Repo | Initial `SKILL.md` Size | Executable CLI | Auto Version Detect | `PostToolUse` Hook | Zero IDE/MCP Deps |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`modern-java-guidance` (`mjg`)** | **5,145 bytes** | ✅ `check` / `search` / `retrieve` / `export` / `init` | ✅ Multi-module Maven & Gradle (bidirectional) | ✅ Antigravity & Claude | ✅ Python stdlib only |
| **`github/awesome-copilot`** (`java-springboot` + `spring-security`) | 9,737 bytes | ❌ Markdown only | ⚠️ Manual read | ❌ None | ✅ |
| **`Amplicode/spring-skills`** (`spring-security-configuration`) | 17,344 bytes | ❌ None | ⚠️ IntelliJ MCP | ❌ None | ❌ Requires IntelliJ MCP |
| **`Santoshrt999/Java-Claude-Skills`** (`java-modernization-review`) | 20,103 bytes | ❌ Markdown only | ❌ None | ❌ None | ✅ |

> Verified on `Santoshrt999/Java-Claude-Skills/examples`: `mjg` automatically detected Java 21 from `pom.xml` and flagged `TradeProcessor.java:15` (`Executors.newFixedThreadPool(10)` → `[JAVA-010]`).

#### 3. Throughput & Latency (`python3 scripts/benchmark.py`, `v0.4.0`, Apple Silicon)

| Benchmark | Workload | Result |
| :--- | :--- | :--- |
| **Repo scan** (`detect` + `scan_target`) | 10 / 100 / 500 / 1,000 Java files | **8.84 ms** / **63.52 ms** / **305.98 ms** / **609.40 ms** (`0.609 ms/file`) |
| **Build file detection** | `pom.xml` / `build.gradle.kts` / `.java-version` | **0.137 ms** / **0.115 ms** / **0.350 ms** |
| **`PostToolUse` hook (in-process)** | Single `.java` file (50 runs) | **p50 1.008 ms** · p95 1.195 ms · max 1.302 ms |
| **CLI subprocess E2E (`mjg hook`)** | Full process spawn (10 runs) | **75.6 ms median** (71.0–237.1 ms) |

---

## Contributors & License

Found a bug, outdated pattern, or missing Java/Spring Boot rule? [Open an issue](https://github.com/wkd09/modern-java-guidance/issues) or submit a pull request.

Licensed under the [MIT License](./LICENSE).
