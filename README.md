# Kigaketto Urakata

[English](README.md) | [日本語](README.ja.md)

Thoughtful tools, in your pocket.

A small CLI toolbox for the unglamorous but troublesome tasks of
development and operations. It runs on the Python 3.12 standard library
only, with no external dependencies.

## Quick start

Run it as a module from the project root.

```bash
python -m kigaketto_urakata --help
python -m kigaketto_urakata --version
```

## Features

### 1. .env diff checker

Compares `.env.example` with `.env` and shows only missing, empty, and
extra keys. **Values are never displayed.** Exits with code 1 when there
is a difference (for CI).

```bash
python -m kigaketto_urakata env-diff .env.example .env
python -m kigaketto_urakata env-diff .env.example .env --json
```

### 2. Log summary

Extracts error lines (ERROR / FATAL / Exception and similar), masks
variable parts such as timestamps and numbers, and aggregates
duplicates. Shows first and last occurrence, ordered by count.

```bash
python -m kigaketto_urakata log-summary app.log
python -m kigaketto_urakata log-summary app.log --warn --top 10
```

### 3. Cron expression explainer

Explains a five-field cron expression (minute, hour, day, month,
weekday) in Japanese and shows the next run times. When both day and
weekday are specified, standard cron OR semantics apply.

```bash
python -m kigaketto_urakata cron '*/15 9-17 * * 1-5'
python -m kigaketto_urakata cron '0 0 29 2 *' --tz UTC --count 3
```

### 4. API diff monitor

Compares two JSON files, or a fetched URL result against a saved
snapshot, and detects added/removed keys and type changes. `--values`
also shows value changes.

```bash
python -m kigaketto_urakata api-diff old.json new.json
python -m kigaketto_urakata api-diff --url https://example.com/api --snapshot snap.json
python -m kigaketto_urakata api-diff --url https://example.com/api --snapshot snap.json --update
```

When no snapshot exists, the first run saves one and later runs compare
against it.

### 5. SSL / DNS / liveness watcher

Checks DNS resolution, TCP connectivity (response time), and the TLS
certificate expiry and issuer. On ports other than 443, `--tls` forces
the TLS check and `--no-tls` skips it.

```bash
python -m kigaketto_urakata watch example.com
python -m kigaketto_urakata watch example.com --port 8443 --tls
```

### 6. GitHub Release draft

Classifies `git log` output or a commit list by Conventional Commits
and generates a Markdown release-notes draft. Breaking changes (`!` or
`BREAKING CHANGE`) are collected at the top.

```bash
python -m kigaketto_urakata release-notes --repo . --range v0.1.0..HEAD --version v0.2.0
git log --oneline | python -m kigaketto_urakata release-notes --input - --version v0.2.0
```

### 7. Dependency update risk list

Compares old and new `package.json` / `requirements.txt` files and
lists major / minor / patch updates in risk order.

```bash
python -m kigaketto_urakata dep-risk old/package.json package.json
python -m kigaketto_urakata dep-risk requirements-old.txt requirements.txt
```

### 8. Unambiguous password generator

Generates passwords excluding easily confused characters such as
`0/O` and `1/l/I`. A word-combination (passphrase) mode is also
available.

```bash
python -m kigaketto_urakata password --length 20 --symbols --count 3
python -m kigaketto_urakata password --words 4 --digit
```

### 9. One-input converter

Auto-detects the input and shows every applicable conversion at once.

```bash
python -m kigaketto_urakata convert 1700000000          # timestamp, bases, bytes
python -m kigaketto_urakata convert '#3a7bd5'           # HEX / RGB / HSL
python -m kigaketto_urakata convert 150cm               # length units
python -m kigaketto_urakata convert 500MB               # size units
python -m kigaketto_urakata convert '2026-01-01 12:00'  # date/time to timestamp
```

### 10. Local webhook receiver

Receives and stores webhooks on a local HTTP server, with listing,
detail view, replay, and diff.

```bash
python -m kigaketto_urakata webhook serve --port 8765
python -m kigaketto_urakata webhook list
python -m kigaketto_urakata webhook show <ID>
python -m kigaketto_urakata webhook replay <ID> --to http://127.0.0.1:3000/hook
python -m kigaketto_urakata webhook diff <ID1> <ID2>
```

Storage defaults to `.kigaketto-webhooks/` (change with `--dir`). IDs
can be given as a prefix.

### 11. Input-based tool suggestions (detect)

Lightly inspects the shape of the input — a cron expression, `.env`
format, JSON, log lines, a URL, a hostname, and so on — and suggests
candidate tools with example commands. It never runs anything
automatically, never sends or stores the input, and masks anything
that looks like a secret in its display. When nothing matches, it
points you to the full tool list (`--help`).

```bash
python -m kigaketto_urakata detect '*/15 9-17 * * 1-5'
python -m kigaketto_urakata detect https://example.com/api/items
python -m kigaketto_urakata detect --file app.log
cat data.json | python -m kigaketto_urakata detect
python -m kigaketto_urakata detect example.com --json
```

The idea is inspired by DevToys' Smart Detection (suggesting suitable
tools from the content at hand). No text, code, or assets were copied.
Sources: https://github.com/DevToys-app/DevToys and
https://www.devtoys.app/doc/articles/extension-development/guidelines/UX/support-smart-detection.html

## Limitations

- Cron support is five-field only (no seconds field, no aliases such as
  `@daily`). Times that do not exist due to daylight saving are shown
  as wall-clock times.
- Log aggregation uses simple regex normalization. Multi-line stack
  traces are handled line by line.
- Dependency risk is judged by numeric comparison of version specifier
  strings. It does not resolve what `^` or `>=` actually installs.
- The webhook receiver is for development. It has no authentication or
  TLS, so keep the default `127.0.0.1` bind. Bodies are stored as text.
- `detect` is a lightweight shape check, so suggestions can be wrong
  or missing. Masking is best-effort; do not paste real secrets around.
- `watch` verifies certificates against the standard trust store.
  Self-signed certificates are reported as TLS failures.

## Development

```bash
python -m unittest discover -s tests -v
```

Tests that would use the network substitute a local server.

## License

MIT License (see `LICENSE`).
