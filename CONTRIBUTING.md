# Contributing

Use the [development guide](docs/development.md) to start the keyless sandbox and run the checks. Open an issue for a feature or a non-sensitive defect. Follow [private reporting](SECURITY.md) for vulnerabilities.

Keep changes focused and describe the behavior, verification commands and any migration requirements in the pull request. For changes affecting financial actions, exercise preparation, explicit approval, cancellation and duplicate confirmation. Preserve the atomic stock, ledger and audit write. Record schema changes with Alembic.

Use synthetic data and disposable PostgreSQL databases. Keep provider credentials, reviewer codes, transcripts and production identifiers out of commits and screenshots. Run the standard suite before requesting review. Follow [AGENTS.md](AGENTS.md) for implementation constraints.
