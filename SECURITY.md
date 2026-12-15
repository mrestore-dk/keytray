# Security policy

## Reporting a vulnerability

If you find a security problem in KeyTray, please **don't open a public issue**. Report it privately instead:

1. Go to the [Security tab](https://github.com/mrestore-dk/keytray/security) of the repository.
2. Click **Report a vulnerability** and describe the problem, how to reproduce it and which version you use.

You'll get a reply as soon as possible, usually within a week. When the problem is fixed, it is mentioned in the release notes, and you are credited if you want to be.

## Supported versions

Only the latest release gets security fixes. KeyTray tells you when a new version is out, unless you have turned off **Check for updates**.

## What KeyTray does that matters for security

- The app window runs on a local web server bound to `127.0.0.1` only. Every request needs a random key that changes each time KeyTray starts, and requests with a foreign `Host` header are rejected.
- KeyTray only sends the HID commands Keychron Launcher itself uses. Changing the polling rate and light is off by default.
- The only automatic network request is the optional daily update check against the GitHub API. Updates are only downloaded when you click **Update now**, and the installer is checked against the SHA256 checksum published with the release before it runs.
- Settings and statistics are stored in `%APPDATA%\KeyTray` on your own PC and are never sent anywhere.
- Release builds are made by GitHub Actions from the public source code.
