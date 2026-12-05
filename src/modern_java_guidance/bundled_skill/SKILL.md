---
name: modern-java-guidance
description: >-
  All-version (Java 8-25, Spring Boot 2.7-3.4+) guardrail and agent skill using
  version detection, `.mjg.toml` team rules, and the `mjg` CLI/Hook scanner to
  prevent production footguns (JPA/Transactions/Security/Concurrency) and
  version-incompatible code. Activate when writing, refactoring, or reviewing
  Java or Spring Boot projects.
---

# Modern Java & Spring Boot Guidance (CLI + Hook + Skill)

AI coding agents make three recurring mistakes in real-world Java / Spring Boot repos:
1. **Production footguns (all versions)**: `@Transactional`/`@Async` on `private`/`final` methods, `@Entity` + Lombok `@Data`, `@ManyToOne` without `FetchType.LAZY`, `new ObjectMapper()`, `new BigDecimal(0.1)`, SQL string concatenation, CORS `"*"` + `allowCredentials(true)`, WebFlux `.block()`, Actuator `"*"`, and prod `ddl-auto: update/create`.
2. **Legacy regression on modern repos**: `javax.*`, `WebSecurityConfigurerAdapter`, `RestTemplate`, `@Autowired` field injection, `new Date()`, `Executors.newFixedThreadPool`, `@MockBean` (Boot 3.4+).
3. **Unsupported future APIs on older repos**: emitting `jakarta.*`, `RestClient`, `record`, Virtual Threads, or `@MockitoBean` inside Java 8/11/17 or Spring Boot 2.7/3.1 projects.

---

## Step 1: Detect Project Versions & Stack First

Before writing or refactoring Java/Spring code, inspect the repo's actual versions and `.mjg.toml`:

```bash
mjg detect .
```

- **Java <= 11**: Respect the configured JDK. Do **not** emit `record`, `sealed`, `.formatted()`, `Stream.toList()`, or Virtual Threads (`COMPAT-004..006`).
- **Java 17**: Use `record`, `sealed`, `switch` expressions, text blocks, `List.of`/`Map.of`, `var`, and `java.time`. Do **not** use Java 21 APIs (`COMPAT-004`).
- **Java 21+**: Use Pattern Matching for `switch`, `SequencedCollection` (`getFirst()`, `getLast()`), and Virtual Threads (`Executors.newVirtualThreadPerTaskExecutor()`) for blocking I/O.
- **Spring Boot 2.x**: Keep `javax.*`, `RestTemplate`/`WebClient`, and `@MockBean`; do **not** emit `jakarta.*` or `RestClient` (`COMPAT-001..003`).
- **Spring Boot 3.0–3.1**: Use `jakarta.*`, `SecurityFilterChain` + Lambda DSL + `requestMatchers()`, constructor injection, and Micrometer Tracing (no Sleuth). Keep `WebClient`/`RestTemplate` (`COMPAT-002`).
- **Spring Boot 3.2–3.3**: Prefer `RestClient` / `@HttpExchange` over `RestTemplate`, and `-Djarmode=tools` extracted JARs in Dockerfiles.
- **Spring Boot 3.4+**: Also replace `@MockBean` / `@SpyBean` with `@MockitoBean` / `@MockitoSpyBean`.

---

## Step 2: Production & Modernization Quick Matrix

| Category | ❌ Avoid | ✅ Safe / Modern Pattern |
| :--- | :--- | :--- |
| **Transactions & AOP** | `@Transactional` / `@Async` on `private`/`final` methods; checked `throws` without `rollbackFor` | `public` non-final bean methods; `@Transactional(rollbackFor = Exception.class)` |
| **JPA / Hibernate** | `@Entity` + `@Data`; bare `@ManyToOne`/`@OneToOne` (EAGER); prod `ddl-auto: update` | `@Getter`/`@Setter`; `@ManyToOne(fetch = FetchType.LAZY)`; `ddl-auto: validate` + Flyway |
| **Spring & Money** | `new ObjectMapper()` in services; `new BigDecimal(0.1)`; `e.printStackTrace()` | Inject `ObjectMapper` bean; `new BigDecimal("0.1")`; SLF4J `log.error("...", e)` |
| **Security & WebFlux** | SQL `"SELECT ... " + var`; CORS `"*"` + `allowCredentials(true)`; Actuator `"*"`; WebFlux `.block()` | Parameterized queries; `allowedOriginPatterns`; explicit endpoints; `flatMap` |
| **Boot 3 / Security 6** | `javax.*`, `WebSecurityConfigurerAdapter`, `.antMatchers()`, `.csrf().disable()` | `jakarta.*`, `@Bean SecurityFilterChain`, `authorizeHttpRequests`, preserve CSRF by default |
| **HTTP & DI (Boot 3.2+)** | `new RestTemplate()`, `@Autowired` field injection | `RestClient.builder()` / `@HttpExchange`, constructor injection (`private final`) |
| **Java 21+ Idioms** | `new Date()`, `Calendar.getInstance()`, `list.get(size()-1)`, `newFixedThreadPool` for I/O | `java.time`, `list.getLast()`, `Executors.newVirtualThreadPerTaskExecutor()` |

---

## Step 3: On-Demand Guides & Team Configuration

Query detailed Before/After examples and caveats without bloating context:
```bash
mjg search "<topic>"      # e.g. mjg search "jpa" or mjg search "transaction" or mjg search "compat"
mjg retrieve <GUIDE_ID>   # e.g. mjg retrieve TX-001, JPA-001, BOOT-002, COMPAT-001
mjg init --profile prod   # generate .mjg.toml (profile, disable, severity, ARCH-001, custom_rules)
```

- **Java 17/21/25 Core**: [references/java-21-25-core.md](./references/java-21-25-core.md)
- **Spring Boot 3.x & Security 6**: [references/spring-boot-3x.md](./references/spring-boot-3x.md)

---

## Step 4: Verify With `mjg check` Before Finishing

```bash
mjg check .                 # respects .mjg.toml; pass --profile prod to skip style nits
mjg check . --sarif out.sarif
mjg export --format semgrep --path . -o .semgrep/modern-java.yaml
```

Fix all `error` findings and address `warning` findings unless a documented architectural/concurrency constraint applies (suppress intentional exceptions inline with `// mjg:ignore <RULE-ID>`).
