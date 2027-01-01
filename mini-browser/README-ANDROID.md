# Android build

The Android shell is an original Kotlin WebView application. Android SDK, Gradle, and a JDK 17 are required. They are not bundled with this repository.

From the repository root, with `ANDROID_HOME` or `ANDROID_SDK_ROOT` configured and an Android SDK platform 34 installed:

```sh
cd android
./gradlew assembleDebug
# output: app/build/outputs/apk/debug/app-debug.apk
./gradlew assembleRelease
# output: app/build/outputs/apk/release/app-release-unsigned.apk
```

On Windows PowerShell use `gradlew.bat assembleDebug` and `gradlew.bat assembleRelease`. A release APK must be signed with your own keystore before distribution. The app requests only the `INTERNET` permission needed by WebView navigation.
