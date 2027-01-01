# MiniBrowser Handoff

## Current total goal and acceptance standard
Deliver an original minimalist browser project with a tested Python core and desktop shell, an original Kotlin Android WebView shell, safe offline behavior, platform packaging helpers, and a runnable CLI and zipapp. Acceptance is the complete unittest suite passing, the zipapp answering `--version` and `--help`, source/package checks passing, and documented toolchain commands being ready.

## Completed changes

- `DESIGN.md` and `README.md` document goals, architecture, security model, platform matrix, features, limitations, screenshots description, and build instructions.
- `minibrowser/urltools.py` implements URL/search normalization, scheme allowlisting, dangerous scheme rejection, IDNA, IPv6, file guards, host whitespace checks, and length limits.
- `minibrowser/tabs.py` and `minibrowser/session.py` implement tab navigation, pinned and private tabs, recently closed tabs, atomic JSON save, and tolerant restore.
- `minibrowser/history.py` implements SQLite visits, counts, search, pruning, private filtering, clear, and corrupt-database recovery.
- `minibrowser/bookmarks.py` implements folder trees, JSON persistence, Netscape HTML import/export, escaping, and nested-folder parsing.
- `minibrowser/settings.py` and `minibrowser/search.py` implement validated settings migration and encoded HTTP(S) search templates.
- `minibrowser/privacy.py` implements suffix blocklists, allowlist overrides, cookie policies, private state, and clear-data scopes.
- `minibrowser/reader.py` implements reader text, skipped HTML sections, links, and Unicode-safe find positions.
- `minibrowser/downloads.py` implements confined sanitized paths, collision names, resumable injected fetching, progress, cancellation, and state recovery.
- `desktop/browser.py` is a thin headless-safe Tkinter shell with address, tabs, navigation buttons, and hooks.
- `android/` contains Kotlin `MainActivity`, WebView settings, manifest, resources, Gradle files, and delegated `gradlew` launchers. `README-ANDROID.md` has exact APK commands.
- `packaging/` contains PyInstaller spec, Windows/Linux/Android scripts, desktop metadata, icon generator, version metadata, and zipapp builder.
- `minibrowser/cli.py` and `minibrowser/__main__.py` provide `--version`, `--help`, URL validation, bookmark import/export, and history search.
- `tests/` contains 90 offline unit and audit tests, including security, robustness, cross-platform, and extended API contracts.

## Verification and real results

- `python3 -m unittest discover -s tests -v` passed all 90 tests.
- `python3 packaging/build-zipapp.py` created `dist/minibrowser.pyz`.
- `python3 dist/minibrowser.pyz --version` printed `minibrowser 1.0.0`.
- `python3 dist/minibrowser.pyz --help` completed successfully.
- `python3 -m py_compile minibrowser/*.py desktop/*.py packaging/*.py` passed.
- Android manifest, layout, styles, and strings XML parsed successfully.
- Packaging metadata parsed successfully and zipapp contents contained only the launcher and `minibrowser/` source files.
- No test or verification failures remain. APK and PyInstaller builds were not run because their external toolchains are not installed in this environment.

## Unfinished items and next first commands

The implementation task is complete. On a machine with the required toolchains, run these commands first.

1. Linux binary and tarball
   ```sh
   cd /home/hatch/workspace/pirten-projects/mini-browser
   ./packaging/build-linux.sh
   ```
2. Windows executable in PowerShell
   ```powershell
   Set-Location C:\path\to\mini-browser
   .\packaging\build-windows.ps1
   ```
3. Android debug and release APKs
   ```sh
   cd android
   ./gradlew assembleDebug
   ./gradlew assembleRelease
   ```
   Windows uses `gradlew.bat assembleDebug` and `gradlew.bat assembleRelease`.

## Key constraints and conclusions

- Core and desktop code use Python standard library APIs only. PyInstaller is a build-time dependency.
- Tests do not make network calls. Downloads use an injected fetcher.
- URL schemes are intentionally limited to `http`, `https`, guarded `about`, and local `file` URLs. Credentials and network file hosts are rejected.
- Bookmark HTML export escapes user-controlled text and URLs. SQLite statements use parameters.
- Download paths are resolved under the configured directory. Unsafe names are sanitized and collisions are renamed.
- The Android app requests only `android.permission.INTERNET`. Android SDK, Gradle, and JDK 17 remain required for APK compilation.
- The Tkinter shell intentionally does not create a window during import. Rendering is delegated to Android WebView; the Python desktop is a thin state and policy shell.
