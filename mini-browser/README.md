# MiniBrowser

MiniBrowser is an original, minimalist web browser project. The reusable core and desktop shell use only the Python standard library. The Android shell is original Kotlin around Android WebView. Tests are offline and do not perform network calls.

## Features

- URL normalization with an HTTP/HTTPS/about/file allowlist, IDNA conversion, search fallback, and dangerous-scheme rejection.
- Tabs with navigation history, pinned tabs, recently closed tabs, private flags, and corruption-tolerant session restore.
- SQLite history with visit counts, search, pruning, and clear operations.
- Folder bookmarks with JSON and Netscape HTML import/export. Export escapes titles and URLs.
- Validated settings with migration, search-engine templates, homepage and new-tab values.
- Tracker blocklist suffix matching with allowlist overrides, cookie policy, private mode, and clear-data scopes.
- Reader text conversion, link extraction, and find-in-page match positions.
- Download state management with filename sanitization, collision renaming, resume offsets, progress, cancellation, and path confinement. Fetching is injected so tests stay offline.
- Tkinter desktop shell with an address bar, tab area, navigation buttons, and settings/bookmark hooks.
- Kotlin Android WebView shell with address bar, back handling, JavaScript toggle, and desktop user-agent toggle.
- CLI commands for URL validation, bookmark import/export, history search, help, and version.

## Screenshots description

The desktop window uses a compact toolbar across the top with Back, Forward, Reload, New, an address field, and Go. A notebook-style tab area fills the remaining window. The Android layout uses the same address-first arrangement with Go and Settings buttons above the WebView. These descriptions document the intended UI without embedding third-party images.

## Quick start

```sh
python3 -m unittest discover -s tests -v
python3 -m minibrowser --help
python3 -m minibrowser --version
python3 -m minibrowser --open example.com
```

## Desktop builds

On Windows, install Python and PyInstaller, then run from PowerShell:

```powershell
python -m PyInstaller --clean --noconfirm packaging/minibrowser.spec
# or run packaging\\build-windows.ps1
```

The executable is `dist\\windows\\MiniBrowser.exe` after the helper completes. On Linux:

```sh
python3 -m pip install pyinstaller
./packaging/build-linux.sh
```

The helper creates `dist/linux/MiniBrowser` and `dist/MiniBrowser-linux.tar.gz`. The project core itself remains standard-library-only. PyInstaller is a build-time tool.

## Android build

Android SDK, Gradle, and JDK 17 are required and are not present in every development environment. From the repository root:

```sh
cd android
./gradlew assembleDebug
# android/app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleRelease
# android/app/build/outputs/apk/release/app-release-unsigned.apk
```

On Windows use `gradlew.bat` for the same tasks. Sign the release APK with your own keystore before distribution. Full notes are in `README-ANDROID.md`.

## Zipapp

Build and verify the runnable archive with:

```sh
python3 packaging/build-zipapp.py
python3 dist/minibrowser.pyz --version
```

## Limitations

The Python shell does not embed a rendering engine. It provides browser state, policy, and a thin Tkinter UI, while Android delegates rendering to WebView. The download manager requires an injected fetcher in core code. The Android project needs the external Android SDK and Gradle toolchain. No claim is made that the small policy lists replace a full browser security or tracking database.

## Repository map

- `minibrowser/` core and CLI
- `desktop/` Tkinter shell
- `android/` Kotlin WebView application
- `packaging/` platform and zipapp helpers
- `tests/` offline regression tests
- `DESIGN.md` architecture and security model
