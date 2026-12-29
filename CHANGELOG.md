# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.2.0] - 2026-12-29

### Added

- Custom scorers via the `promptbench.scorers` Python entry point group:
  register your own checks without patching the package
- Factory-style scorers: `my_scorer:arg` calls the entry point as
  `factory(arg)` so scorers can be parameterised from the suite
- Plugin results accept a bool or a numeric score (passes when >= 1.0);
  malformed returns raise a clear `TypeError`

## [0.1.0] - 2026-11-17

First usable release.

### Added

- Suite format and case loader (JSON), with per-case weights and tags
- Deterministic scorer registry: exact match, regex, contains, JSON field
  checks, length bounds and latency budget
- Built-in `echo`, `upper` and `mock` models so suites run fully offline
- Baseline recording and regression diffing with exit codes suitable for CI
- Command line interface: `run`, `baseline` and `compare` subcommands