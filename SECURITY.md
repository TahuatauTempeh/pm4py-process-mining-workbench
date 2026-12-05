# Security Policy

## Supported Versions

Only the latest code on the `main` branch is actively maintained.

| Version | Supported |
| ------- | --------- |
| `main` (latest) | :white_check_mark: |
| Older commits | :x: |

## Security Considerations

- This application runs **100% locally** on your machine and does not transmit event log data (`.xes` / `.xes.gz`) over the network.
- Only load `.xes` or `.xes.gz` event logs from trusted sources, as XML parsing and gzip decompression process untrusted file structures.
- Temporary files created when decompressing `.xes.gz` logs or rendering Petri net previews are stored in the OS temporary directory and cleaned up automatically.

## Reporting a Vulnerability

If you discover a security issue or dependency vulnerability:

1. **Do not** open a public issue with exploit details.
2. Report it privately using GitHub's **Security Advisories** tab (`Security` → `Advisories` → `Report a vulnerability`) on this repository, or contact the maintainer directly.
3. Please include steps to reproduce the issue, your Python/PM4Py version, and any relevant error logs.

You can expect an initial acknowledgment within **7 days**. Once reviewed, confirmed issues will be patched on `main`, and declined reports will receive a brief explanation.
