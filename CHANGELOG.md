# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Fixed
- The Comparison page scores each repeated run by its own evaluations and recommends on the model's average across runs, instead of reusing the last run's score for every run of that model (#45).
- Required and forbidden phrase rules fold the Turkish dotless i (U+0131) to `i`, so a phrase written as `ısparta` matches `ISPARTA`; words that differ only in that letter are no longer told apart (#43).
- The Markdown export no longer turns quotes and apostrophes in model output into `&quot;` and `&#x27;`, so JSON answers stay readable; `&`, `<` and `>` are still escaped (#41).
- The JSON Schema check records a failed `json_schema` result for an unresolvable `$ref` instead of raising and aborting the evaluation of all runs, resolves local references only (no network fetch of remote `$ref`s), and treats `NaN`/`Infinity` output as invalid JSON (#39).
- `EvaluationConfig` rejects a judge model without a judge criterion (and the reverse) instead of silently skipping the LLM judge, so the New Benchmark form now reports the incomplete judge setup (#37).
- A failing judge call (rate limit, timeout, unknown judge model) no longer aborts the benchmark and loses the completed runs; it is recorded as an `llm_judge` result with no score and a redacted `Judge call failed: ...` explanation (#35).
- `redact_secrets` also redacts JSON/dict-style entries with a quoted key (`{"api_key": "..."}`), `password` values and `Bearer <token>` outside an `Authorization:` header, so provider error bodies no longer leak them (#33).
- Required and forbidden phrase checks treat the Turkish dotted capital `İ` as `i`, so `İstanbul` matches `istanbul` (and vice versa) instead of a missed required phrase or a forbidden phrase slipping through (#31).

### Changed
- Dependabot proposes monthly, grouped updates for pip and GitHub Actions dependencies and the Docker base image, and CI fails when coverage drops below 90% instead of 80% (#23).

### Added
- The Markdown export lists token counts and estimated cost per run, and shows the provider error of failed runs (HTML-escaped) instead of an empty block (#17).

### Fixed
- `BenchmarkRunner` raises a clear `ValueError` for a `max_concurrency` below 1 instead of hanging forever on a zero-slot semaphore (#29).
- `EvaluationConfig` rejects blank required or forbidden phrases and empty regular expressions instead of creating rules that always pass or always fail (#27).
- A failed JSON Schema check explains itself with the failing path and reason (`$.items[1].id: ... is not of type 'integer'`, elided to 300 characters) instead of storing the whole schema and model output, and invalid JSON reports its line and column (#21).
- Required and forbidden phrase rules compare text after Unicode NFKC normalization, so composed and decomposed accents or fullwidth forms no longer score a correct answer as failed or let a forbidden phrase through (#19).
- LLM judge verdicts wrapped in explanatory text (or a fence inside prose) are parsed instead of being stored as parse failures; replies without a valid payload still produce no score (#15).
- Regex patterns are validated with the same `regex` engine that evaluates them, so Unicode properties such as `\p{L}` are accepted instead of rejected as invalid (#11).

### Changed
- Added UI regression tests for Comparison responses, missing costs, evaluation averages, and model recommendations, including failed runs and unavailable scores.
- Added UI regression tests for New Benchmark form validation and submission, protecting model selection, parameter mapping, and evaluation criteria from regressions.
- Added UI regression tests for History search, empty states, and reopening saved comparisons without retaining another run's evaluations.

## [0.1.0] - 2026-10-17

### Added
- Parallel prompt benchmarks across models through LiteLLM, including key-free Demo models.
- Metrics: latency, time to first token, token usage (with a labelled character-based fallback) and estimated cost. Cost stays unavailable when pricing is unknown, rather than showing zero.
- Evaluations: required/forbidden phrases, regex with a per-pattern timeout, word limits, JSON Schema and an optional LLM-as-a-Judge.
- SQLite run history and a Streamlit comparison UI.
- JSON, CSV and Markdown exports, hardened against spreadsheet formula and Markdown fence injection.
- Security defaults: prompt logging off, custom provider URLs blocked from local and private networks, and secrets redacted from provider errors.
- Docker image and CI quality checks.

### Fixed
- The Streamlit UI tests resolve the app path from the test file, so they pass on newer Streamlit (#3).

### Changed
- GitHub Actions upgraded to the Node 24 majors (#1).
- Tests added for provider retry, request building, chunk parsing, the custom URL guard and secret redaction (#5).
