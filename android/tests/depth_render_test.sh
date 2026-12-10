#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
SDK="${ANDROID_SDK_ROOT:-$HOME/Library/Android/sdk}"
NDK="${ANDROID_NDK_HOME:-$SDK/ndk/27.2.12479018}"
OUT="$ROOT/work/android-tests/depth-render"
SPINE="$ROOT/vendor/spine-runtimes/spine-c/spine-c"
BRIDGE="$ROOT/shared/spine-bridge"
NATIVE="$ROOT/android/app/src/main/cpp"
ANGLE="$SDK/emulator/lib64/gles_angle"
HEADERS="$NDK/toolchains/llvm/prebuilt/darwin-x86_64/sysroot/usr/include"
mkdir -p "$OUT/include"
"$ROOT/data/venv/bin/python" - "$OUT" "$ROOT" <<'PY'
from pathlib import Path
import sys
sys.path.insert(0, str(Path(sys.argv[2]) / "macos/tests"))
from depth_render_test import fixture
for name, state, mode in (("default", {}, "BLEND"), ("writes", dict(zWrite=1), "BLEND"),
                          ("read-only", dict(zWrite=0), "BLEND"), ("after-writers", dict(zWrite=0), "OPAQUE")):
    fixture(Path(sys.argv[1]), name, state, mode)
PY
cd "$OUT"
for header in EGL GLES3 KHR; do
    ln -sfn "$HEADERS/$header" "include/$header"
done
clang -O1 -w -I "$SPINE/include" -I "$BRIDGE/include" -c "$SPINE"/src/spine/*.c "$BRIDGE/spine_bridge.c"
clang++ -std=c++17 -O1 -I include -I "$BRIDGE/include" -I "$ROOT/shared/scene" -I "$ROOT/shared/third_party" -I "$NATIVE" \
    "$ROOT/android/tests/depth_render_test.cpp" "$NATIVE/gl_stage.cpp" "$NATIVE/gl_texture.cpp" \
    "$NATIVE/gl_renderer.cpp" *.o -L "$ANGLE" -lGLESv2 -lEGL -o depth_render_test
DYLD_LIBRARY_PATH="$ANGLE" ./depth_render_test "$OUT/data/spots"
