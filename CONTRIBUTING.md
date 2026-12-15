# Contributing to KeyTray

Thanks for wanting to help! Bug reports, testing with other Keychron mice, translations and code are all welcome.

## Report a bug or test another mouse

Use the [issue templates](https://github.com/mrestore-dk/keytray/issues/new/choose). Always include the text from **Mouse info → Copy info** in the tray menu. It tells us the device, firmware and connection without any personal data.

## Build and test

You need Windows and Python 3.11 or newer.

```
pip install -r requirements-dev.txt
pytest                  # runs without a mouse, using a simulated G6 HE + TurboLink 8K
ruff check src tests
build.bat               # builds dist\KeyTray\KeyTray.exe
```

The tests also run on GitHub for every push and pull request.

## Rules for code that talks to the mouse

- Only send HID commands that Keychron Launcher itself uses, and note where in the Launcher code they come from. Never guess bytes.
- Anything that changes settings on the mouse must be opt-in and off by default.
- Add or update a test in `tests/` with the simulated mouse in `tests/conftest.py`.

## Translations

All app texts are in `src/i18n.py` (tray menu, notifications) and in the `T` object in `src/ui.html` (window). Add a new language with the same keys as `en`. The tests check that no key is missing. The manual is in `docs/MANUAL.md`.

## Pull requests

- One change per pull request, with a short description of what and why.
- Run `pytest` and `ruff check` before you submit.
- Add a line to `CHANGELOG.md` under **Unreleased**.
