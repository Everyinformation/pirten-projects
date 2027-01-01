# MiniBrowser Design

MiniBrowser is an original, minimalist browser project with a Python standard-library core and desktop shell, plus an Android Kotlin WebView shell.

## Goals

- Provide safe, testable URL handling, tabs, sessions, history, bookmarks, settings, privacy controls, reader mode, downloads, and a small CLI.
- Keep core and desktop code dependency-free beyond the Python standard library.
- Keep the Android implementation original Kotlin using Android WebView.
- Make security decisions explicit and covered by offline tests.

## Architecture

- `minibrowser/` contains reusable Python modules. The CLI is `python -m minibrowser`.
- `desktop/` contains a thin Tkinter shell. It imports core modules and creates windows only from its guarded entry point.
- `android/` contains a Kotlin Android WebView application with an address bar, navigation controls, and settings hooks.
- `tests/` contains offline unit tests using temporary directories and injected fakes.
- `packaging/` contains PyInstaller, zipapp, and platform build helpers.

## Security model

URL schemes are allowlisted to `http`, `https`, guarded `about`, and guarded local `file` URLs. Script schemes and top-level `data:` are rejected. Download paths are confined to the selected download directory. Bookmark HTML export escapes user data. SQLite queries use parameters. Private mode avoids persistent history and download metadata.

## Packaging matrix

| Target | Artifact | Toolchain |
|---|---|---|
| Windows | `MiniBrowser.exe` | Python, PyInstaller on Windows |
| Linux | binary and tarball | Python, PyInstaller on Linux |
| Android | debug or release `.apk` | Android SDK and Gradle |

APK compilation needs an Android SDK and Gradle installation. They are intentionally not assumed in this environment.
