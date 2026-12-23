# Contributing

AutoAlarms is in early development, and its design is still being built out. Please open an issue before
starting larger changes.

## Setup

You need Python 3.12 or newer and [gitleaks](https://github.com/gitleaks/gitleaks), which the pre-push hook uses.

```bash
python -m venv .venv && source .venv/bin/activate
make setup
make check   # lint, types and tests; CI runs the same
make fix     # apply formatting
```

## Expectations

- Read [docs/references/design.md](docs/references/design.md) first; its invariants are binding.
- New behaviour comes with tests. Code that writes to a cloud must also prove that a second run changes nothing.
- A default threshold needs a link to its source, or a label saying it is ours.
- Never commit secrets, account IDs or private company details.

Contributions are accepted under the [Apache-2.0](LICENSE) licence.
