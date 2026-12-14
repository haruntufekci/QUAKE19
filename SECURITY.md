# Security Policy

## Supported Versions

| Version | Supported |
|---|---|
| `0.1.x` (current release candidate) | Yes |

## Security Model & Intended Deployment Boundary

QUAKE19 is designed strictly as a **local, single-user scientific workstation application** bound to `127.0.0.1:8719`:

- **Localhost-Only Binding:** Do **not** expose QUAKE19 directly to public networks (`0.0.0.0`) without an authenticating reverse proxy.
- **`POST /api/shutdown`:** This endpoint exists to support graceful shutdown from the local browser cockpit (`launcher.py`). It is intentionally unauthenticated for localhost-only desktop use and must never be exposed on untrusted networks.
- **No Secrets Stored:** QUAKE19 does not require or store API keys, credentials, or user accounts.
- **Frontend Hardening Roadmap:** Upstream catalog strings (e.g., earthquake place names) are rendered in `static/index.html`; replacing `innerHTML` with DOM-safe escaping (`textContent`) is tracked as a P1 hardening task in `ROADMAP.md`.

## Reporting a Vulnerability

Please **do not** open a public GitHub issue for security vulnerabilities. Instead:

1. Use **GitHub Private Vulnerability Reporting (Security Advisories)** on the repository once published.
2. Provide a clear description, affected file(s), and minimal reproduction steps.
3. We aim to acknowledge reports within 7 days and coordinate a fix before public disclosure.
