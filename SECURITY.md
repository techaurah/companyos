# Security Policy

## Supported versions

| Version | Supported |
|---|---|
| 0.1.x | Yes |
| < 0.1 | No |

## Reporting a vulnerability

Please do **not** open a public issue for a security vulnerability.

Report privately through GitHub's security advisory flow on this
repository ("Security" tab, "Report a vulnerability"), or by email to
the TechAurah team via the contact route at https://techaurah.com.

Please include: the affected version, a description of the issue, and
the steps or proof of concept needed to reproduce it.

We aim to acknowledge reports within 3 business days and to agree a
disclosure timeline with the reporter.

## Scope notes

DeptOS's security model is its approval gates, so gate bypasses are
the highest-severity class here:

- Any path where a department action that the policy table marks as
  owner-gated (spend above the threshold, publishing, external sends,
  deploys, pricing) executes **without** a recorded owner decision is
  a vulnerability: please report it.
- Any path where one approved action can execute twice (idempotency
  failure on resume or retry) is a vulnerability.
- Credentials are read from environment variables only and must never
  appear in state, artifacts, logs, or reports. A leak of a provider
  key into any of those is a vulnerability.
- The v1 API ships without an authentication layer and is documented
  as trusted-network only. Findings about that documented limitation
  are welcome as issues, not security reports; a way to reach the API
  surface that the docs do not describe is a report.
