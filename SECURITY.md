# Security Policy

## Supported versions

There are currently **no released or supported versions**. The default branch is pre-release software.
Security fixes are applied to the current development line only.

## Reporting a vulnerability

Do not open a public issue containing exploit details, credentials, private repository information, or
a vulnerability that could put users' development environments at risk.

If GitHub private vulnerability reporting is enabled for this repository, use **Security → Report a
vulnerability**. If that option is not available, open a minimal public issue stating only that you
need a private channel for a security report; do not include sensitive technical details in that issue.

Useful private reports include:

- affected commit/version,
- reproduction conditions,
- security impact,
- proof of concept where safe,
- suggested mitigation if known.

## Scope

Security-relevant areas include generated-path containment, destructive file handling, dependency
supply chain, unsafe parsing, command execution, and GitHub Actions credentials.

Manufacturing accuracy defects are important bugs but are not automatically security vulnerabilities.

<p align="center">
  From Munich with 🖤
</p>
