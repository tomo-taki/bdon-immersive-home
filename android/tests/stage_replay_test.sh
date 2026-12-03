#!/usr/bin/env bash
# Run the Android stage with the Mac emulator's GLES library; no device is needed.
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}"
NDK="${ANDROID_NDK_HOME:-$SDK/ndk/27.2.12479018}"
SPOTS="${1:-$ROOT/data/spots}"
if [[ ! -f "$SPOTS/index.json" ]]; then
    echo "Usage: stage_replay_test.sh /path/to/spots" >&2
    exit 1
fi
SPOTS="$(cd "$SPOTS" && pwd)"
OUT="$ROOT/work/android-tests/stage-replay"
SPINE="$ROOT/vendor/spine-runtimes/spine-c/spine-c"
BRIDGE="$ROOT/shared/spine-bridge"
NATIVE="$ROOT/android/app/src/main/cpp"
ANGLE="$SDK/emulator/lib64/gles_angle"
HEADERS="$NDK/toolchains/llvm/prebuilt/darwin-x86_64/sysroot/usr/include"
mkdir -p "$OUT/include"
cd "$OUT"
for header in EGL GLES3 KHR; do
    ln -sfn "$HEADERS/$header" "include/$header"
done

clang -O1 -w -I "$SPINE/include" -I "$BRIDGE/include" -c "$SPINE"/src/spine/*.c "$BRIDGE/spine_bridge.c"
clang++ -std=c++17 -O1 -I include -I "$BRIDGE/include" -I "$ROOT/shared/scene" -I "$ROOT/shared/third_party" -I "$NATIVE" \
    "$ROOT/android/tests/stage_replay_test.cpp" "$NATIVE/gl_stage.cpp" "$NATIVE/gl_texture.cpp" *.o \
    -L "$ANGLE" -lGLESv2 -lEGL -o stage_replay_test
DYLD_LIBRARY_PATH="$ANGLE" ./stage_replay_test "$SPOTS"
