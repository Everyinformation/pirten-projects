#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")/../android"
./gradlew assembleDebug
printf '%s\n' 'Created android/app/build/outputs/apk/debug/app-debug.apk'
