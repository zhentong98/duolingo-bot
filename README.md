# duolingo-bot

This repo contains the Phase 1 MVP for mirroring an Android device into a local web UI and sending taps back through `adb`.

## Prerequisites

- macOS with `adb` installed
- Python 3.11+
- Node 18+
- `uv` recommended for Python dependency management
- Android phone
- USB or wireless debugging enabled on the phone

## Project Layout

- `docs/requirements.md`: current MVP requirements
- `docs/plans/2026-03-17-screen-mirror-mvp.md`: implementation plan
- `backend/`: FastAPI app for adb device, display, screenshot, and tap APIs
- `frontend/`: React + Vite UI with polling-based screen preview
- `scripts/capture_android_frame.sh`: single-frame verification script

## Quick Start

Install backend dependencies:

```bash
cd backend
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"
```

Install frontend dependencies:

```bash
cd frontend
npm install
```

Run both services:

```bash
./start.sh
```

Open `http://localhost:5173`.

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

## Current MVP Behavior

- Lists connected Android devices through `adb`
- Lists available displays and prefers the active display by default
- Polls screenshots over HTTP every 500ms
- Sends browser click coordinates back to Android with `adb shell input tap`

## Known Limitations

- Phase 1 only targets Android
- Secondary display tap support depends on the device and Android version
- Screenshot refresh rate is limited by `adb screencap`
