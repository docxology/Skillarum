# Security policy

## Supported versions

Security fixes are provided for the latest released version of Skillarum and
the current `main` branch. Older versions are not maintained.

## Reporting a vulnerability

Report vulnerabilities privately through GitHub's security advisory form:

<https://github.com/docxology/Skillarum/security/advisories/new>

Do not open a public issue for a suspected vulnerability. If you are unsure
whether something is sensitive, report it privately first.

Please include:

- A description of the issue and its potential impact.
- A minimal reproduction, or the exact command and input that triggers it.
- The affected version or commit, operating system, and Python version.
- Any relevant logs, with credentials and private data redacted.

## What to expect

Reports are reviewed on a best-effort basis, typically within a few business
days. The maintainer will confirm receipt, ask for clarification if needed,
and coordinate a fix and disclosure timeline with the reporter. Please allow
time for a fix before publishing details publicly.

## Scope

In scope:

- The `skillarum` Python package, CLI, MCP server, and read-only HTTP server.
- Package validation, packing, signing, installation, and drift checks.
- The committed skill packages, discovery index, and Claude plugin in this
  repository.
- Browser-independent security boundaries such as SSRF protection, path
  confinement, and generated-content validation.

Out of scope:

- Vulnerabilities in third-party websites or services that Skillarum can
  crawl or reference.
- Content issues in generated skills that are already covered by the
  project's source-bounded, untrusted-data contract; report missing evidence
  through the issue tracker instead.
- Findings that require physical access to the user's machine or a compromised
  local account.

## Safe harbor

Good-faith research that follows this policy, avoids privacy violations and
service disruption, and does not access data beyond the reporter's own is
welcome. Do not test against systems you do not own or have permission to
test.
