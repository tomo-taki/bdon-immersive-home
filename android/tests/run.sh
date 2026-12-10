#!/usr/bin/env bash
set -euo pipefail
REPO="$(cd "$(dirname "$0")/../.." && pwd)"
JDK="${JAVA_HOME:-/Applications/Android Studio.app/Contents/jbr/Contents/Home}"
OUT="$REPO/work/android-tests"
mkdir -p "$OUT"
"$JDK/bin/javac" -d "$OUT" \
  "$REPO/android/app/src/main/java/com/bdon/immersivehome/PlaybackVisibility.java" \
  "$REPO/android/tests/PlaybackVisibilityTest.java" \
  "$REPO/android/app/src/main/java/com/bdon/immersivehome/WakeShuffle.java" \
  "$REPO/android/tests/WakeShuffleTest.java" \
  "$REPO/android/app/src/main/java/com/bdon/immersivehome/ShuffleTimer.java" \
  "$REPO/android/tests/ShuffleTimerTest.java" \
  "$REPO/android/app/src/main/java/com/bdon/immersivehome/PageMotion.java" \
  "$REPO/android/app/src/main/java/com/bdon/immersivehome/TiltPose.java" \
  "$REPO/android/tests/CameraInputTest.java"
"$JDK/bin/java" -cp "$OUT" com.bdon.immersivehome.ShuffleTimerTest
"$JDK/bin/java" -cp "$OUT" com.bdon.immersivehome.PlaybackVisibilityTest
"$JDK/bin/java" -cp "$OUT" com.bdon.immersivehome.WakeShuffleTest
"$JDK/bin/java" -cp "$OUT" com.bdon.immersivehome.CameraInputTest
clang++ -std=c++17 -I "$REPO/android/app/src/main/cpp" -I "$REPO/shared/scene" \
  -I "$REPO/shared/third_party" "$REPO/android/tests/camera_angles_test.cpp" -o "$OUT/camera_angles_test"
"$OUT/camera_angles_test"
bash "$REPO/android/tests/run_playback.sh"

# Supply exported Spots to also compare complete Spine poses through the macOS emulator's GLES library.
if [[ $# -gt 0 ]]; then
  bash "$REPO/android/tests/depth_render_test.sh"
  bash "$REPO/android/tests/stage_replay_test.sh" "$1"
fi
