# Code signing policy

Windows releases of KeyTray are signed through the free [SignPath Foundation](https://signpath.org) open source program.

Free code signing provided by [SignPath.io](https://about.signpath.io), certificate by [SignPath Foundation](https://signpath.org).

## Team roles

| Role | Who |
|---|---|
| Author / committer | [mrestore-dk](https://github.com/mrestore-dk) |
| Reviewer | [mrestore-dk](https://github.com/mrestore-dk) |
| Approver | [mrestore-dk](https://github.com/mrestore-dk) |

All team members use multi-factor authentication on GitHub and SignPath.

## How releases are built and signed

1. Every release is built from this public repository by GitHub Actions (`.github/workflows/build.yml`) on GitHub-hosted runners.
2. The unsigned `KeyTray.exe` produced by the workflow is submitted to SignPath, which verifies that it came from that workflow run.
3. Signing requests are approved manually by the approver before the signed file is attached to a GitHub release.
4. Only binaries built from this repository are signed. No third-party binaries are signed with this certificate.

## Privacy

KeyTray does not send any data about the user anywhere; the only network request is an optional update check against GitHub. See [PRIVACY.md](PRIVACY.md).

## Verify a download

```powershell
Get-AuthenticodeSignature .\KeyTray.exe | Format-List Status, SignerCertificate
```
