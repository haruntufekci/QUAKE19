# Contributing to QUAKE19

Thank you for your interest in contributing to **QUAKE19 — Open Seismic Science**.

## Core Scientific & Legal Invariants

Every pull request must uphold these non-negotiable rules:

1. **No False Scientific Claims:** QUAKE19 is a seismic observation and research platform. Never market or frame features as deterministic earthquake prediction, official early warning, or life-safety guarantees.
2. **Strict Data-Provenance Isolation:** Never mix `SYNTHETIC_TEST`, `ARCHIVE_OBSERVED`, `REPLAY_OBSERVED`, or `METADATA_ONLY` streams with `LIVE_OBSERVED` data.
3. **Fail-Closed Data Licensing:** Do **not** commit raw third-party miniSEED waveforms, SQLite runtime databases, local paths, API keys, or assets with unverified licenses.
4. **Apache-2.0 Contributions:** By submitting a contribution, you agree that your original code is licensed under [Apache-2.0](LICENSE) (Section 5 of Apache-2.0).

## Development Workflow

1. Fork the repository and create a topic branch (`git checkout -b fix/your-topic`).
2. Install development dependencies:
   ```bash
   python -m pip install -r requirements-dev.txt
   ```
3. Run the offline unit & verification test suite before pushing:
   ```bash
   pytest
   ```
4. Keep changes focused, document limitations honestly, and update `CHANGELOG.md` / tests where appropriate.
5. Open a Pull Request using the PR template and link any related issue.

## Reporting Bugs & Requesting Features

Use the GitHub Issue templates (`.github/ISSUE_TEMPLATE/`). Include your OS, Python version, ObsPy version, and exact reproduction steps.
