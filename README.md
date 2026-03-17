# duolingo-bot

This repo currently contains project requirements, an implementation plan, and a minimal verification script for reading an Android phone screen over `adb`.

## Prerequisites

- macOS with `adb` installed
- Android phone
- USB cable
- USB debugging enabled on the phone

## Verify Device Access

Run:

```bash
adb devices
```

You should see one device in the `device` state after you accept the RSA prompt on the phone.

## Capture One Frame

Run:

```bash
bash scripts/capture_android_frame.sh
```

The script saves a PNG to `tmp/android-frame.png`.

On some phones with multiple displays, the script automatically detects the main display ID before capturing.

You can also pass a custom output path:

```bash
bash scripts/capture_android_frame.sh /tmp/duolingo-frame.png
```
