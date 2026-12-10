#!/usr/bin/env bash
set -eu
repo="$(cd "$(dirname "$0")/../.." && pwd)"
sdk="${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}"
ndk="${ANDROID_NDK_HOME:-$sdk/ndk/27.2.12479018}"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT

# Use the NDK graphics declarations and stub the window for a host render thread.
for include in "$ndk"/toolchains/llvm/prebuilt/*/sysroot/usr/include; do
    for dir in EGL GLES3 KHR; do ln -s "$include/$dir" "$out/$dir"; done
    break
done
mkdir "$out/android"
touch "$out/android/log.h"
cat > "$out/android/native_window.h" <<'WINDOW'
struct ANativeWindow { int width = 128, height = 128; };
inline int ANativeWindow_getWidth(ANativeWindow* w) { return w->width; }
inline int ANativeWindow_getHeight(ANativeWindow* w) { return w->height; }
inline void ANativeWindow_release(ANativeWindow*) {}
WINDOW
"${CXX:-c++}" -std=c++17 -pthread -DANDROID -I"$out" -I"$repo/shared/scene" \
    -I"$repo/shared/third_party" -I"$repo/shared/spine-bridge/include" \
    -I"$repo/android/app/src/main/cpp" "$repo/android/tests/playback_test.cpp" -o "$out/playback"
"$out/playback"
