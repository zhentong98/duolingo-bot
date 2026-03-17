#!/usr/bin/env bash

set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUTPUT_PATH="${1:-$ROOT_DIR/tmp/android-frame.png}"

mkdir -p "$(dirname "$OUTPUT_PATH")"

if ! command -v adb >/dev/null 2>&1; then
  echo "adb not found. Install Android Platform Tools first." >&2
  exit 1
fi

DEVICE_COUNT="$(adb devices | awk 'NR > 1 && $2 == "device" { count += 1 } END { print count + 0 }')"

if [[ "$DEVICE_COUNT" -eq 0 ]]; then
  echo "No authorized Android device detected." >&2
  echo "1. Enable Developer Options on the phone." >&2
  echo "2. Turn on USB debugging." >&2
  echo "3. Connect the phone by USB and accept the RSA prompt." >&2
  exit 1
fi

DISPLAY_ID="$(adb shell dumpsys SurfaceFlinger --display-id | awk '/Display / { gsub(/[()]/, "", $2); print $2; exit }')"

if [[ -z "$DISPLAY_ID" ]]; then
  echo "Could not determine the main display ID." >&2
  exit 1
fi

adb exec-out screencap -p -d "$DISPLAY_ID" >"$OUTPUT_PATH"
echo "Saved frame to $OUTPUT_PATH"
