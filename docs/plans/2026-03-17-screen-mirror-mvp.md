# Screen Mirror MVP Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** Build a local web app that mirrors an Android phone screen via periodic ADB screenshots (HTTP polling) and supports click-to-tap control (HTTP POST).

**Architecture:** Python FastAPI backend handles all ADB communication — device detection, display listing, screenshot capture (with PNG validation), tap execution. React+Vite frontend polls the backend for screenshots and sends tap coordinates via POST. Phase 1 全部走 HTTP，不用 WebSocket。

**Tech Stack:** Python 3.11+, FastAPI, uvicorn, adb | React 18, Vite, TypeScript

---

## Task 1: Backend Project Scaffold

**Files:**
- Create: `backend/pyproject.toml`
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`

**Step 1: Create backend project structure**

```bash
mkdir -p backend/app
```

**Step 2: Write pyproject.toml**

```toml
[project]
name = "duolingo-mirror"
version = "0.1.0"
requires-python = ">=3.11"
dependencies = [
    "fastapi>=0.115",
    "uvicorn[standard]>=0.34",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "httpx>=0.27", "anyio[trio]>=4.0"]
```

注意：不需要 `websockets` 依赖，Phase 1 全走 HTTP。

**Step 3: Write minimal FastAPI app**

```python
# backend/app/main.py
from fastapi import FastAPI

app = FastAPI(title="Duolingo Mirror")

@app.get("/health")
async def health():
    return {"status": "ok"}
```

**Step 4: Create empty __init__.py**

```python
# backend/app/__init__.py
```

**Step 5: Install dependencies and verify**

优先用 uv，如果没装就回退 pip + venv。

```bash
cd backend

# Option A: uv (推荐)
uv venv
source .venv/bin/activate
uv pip install -e ".[dev]"

# Option B: pip + venv (fallback)
# python -m venv .venv
# source .venv/bin/activate
# pip install -e ".[dev]"

uvicorn app.main:app --host 0.0.0.0 --port 8000 &
curl http://localhost:8000/health
# Expected: {"status":"ok"}
kill %1
```

**Step 6: Commit**

```bash
git add backend/
git commit -m "feat: scaffold backend with FastAPI"
```

---

## Task 2: ADB Device Detection Module

**Files:**
- Create: `backend/app/adb.py`
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/test_adb.py`

**Step 1: Write the failing tests**

```python
# backend/tests/test_adb.py
import subprocess
from unittest.mock import patch
from app.adb import list_devices, AdbError

def test_list_devices_returns_device_ids():
    fake_output = "List of devices attached\nABC123\tdevice\nXYZ789\tdevice\n\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_output
        )
        devices = list_devices()
    assert devices == ["ABC123", "XYZ789"]

def test_list_devices_ignores_unauthorized():
    fake_output = "List of devices attached\nABC123\tunauthorized\n\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_output
        )
        devices = list_devices()
    assert devices == []

def test_list_devices_raises_on_no_adb():
    with patch("subprocess.run", side_effect=FileNotFoundError):
        try:
            list_devices()
            assert False, "Should have raised"
        except AdbError as e:
            assert "adb not found" in str(e).lower()
```

**Step 2: Run tests to verify they fail**

```bash
cd backend && python -m pytest tests/test_adb.py -v
# Expected: ModuleNotFoundError
```

**Step 3: Implement adb module**

```python
# backend/app/adb.py
import subprocess
import re

class AdbError(Exception):
    pass

def _run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    try:
        return subprocess.run(
            ["adb", *args],
            capture_output=True,
            text=True,
            timeout=10,
            **kwargs,
        )
    except FileNotFoundError:
        raise AdbError("adb not found. Install Android Platform Tools.")
    except subprocess.TimeoutExpired:
        raise AdbError(f"adb command timed out: {args}")

def list_devices() -> list[str]:
    result = _run(["devices"])
    devices = []
    for line in result.stdout.strip().splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) == 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices
```

**Step 4: Run tests to verify they pass**

```bash
python -m pytest tests/test_adb.py -v
# Expected: 3 passed
```

**Step 5: Commit**

```bash
git add backend/app/adb.py backend/tests/
git commit -m "feat: add ADB device detection with tests"
```

---

## Task 3: Display Listing

**Files:**
- Modify: `backend/app/adb.py`
- Modify: `backend/tests/test_adb.py`

**Step 1: Write the failing tests**

```python
# append to backend/tests/test_adb.py
from app.adb import list_displays

def test_list_displays_parses_ids():
    fake_output = "Display 4619827677550801152 (HWC display 0): port=0 pnpId=BOE active config=0\nDisplay 4619827677550801153 (HWC display 1): port=1 pnpId=SEC active config=0\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_output
        )
        displays = list_displays("DEVICE1")
    assert len(displays) == 2
    assert displays[0]["id"] == "4619827677550801152"
    assert displays[0]["name"] == "HWC display 0"

def test_list_displays_active_display_first():
    """Active display should be sorted to the front."""
    fake_output = (
        "Display 111 (HWC display 0): port=0 pnpId=BOE config=0\n"
        "Display 222 (HWC display 1): port=1 pnpId=SEC active config=0\n"
    )
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_output
        )
        displays = list_displays("DEVICE1")
    assert displays[0]["id"] == "222"
    assert displays[0]["is_active"] is True

def test_list_displays_empty():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=""
        )
        displays = list_displays("DEVICE1")
    assert displays == []
```

**Step 2: Implement list_displays**

```python
# add to backend/app/adb.py

def list_displays(device_id: str) -> list[dict]:
    """List displays, sorted with the first active display at the front."""
    result = _run(["-s", device_id, "shell", "dumpsys", "SurfaceFlinger", "--display-id"])
    displays = []
    for match in re.finditer(r"Display (\d+) \(([^)]+)\):([^\n]*)", result.stdout):
        rest_of_line = match.group(3)
        is_active = "active" in rest_of_line.split("config")[0] if "config" in rest_of_line else "active" in rest_of_line
        displays.append({
            "id": match.group(1),
            "name": match.group(2),
            "is_active": is_active,
        })
    # Sort: active displays first, then preserve original order
    displays.sort(key=lambda d: (not d["is_active"]))
    return displays
```

**Step 3: Run tests**

```bash
python -m pytest tests/test_adb.py -v
# Expected: all passed
```

**Step 4: Commit**

```bash
git add backend/app/adb.py backend/tests/test_adb.py
git commit -m "feat: add display listing from SurfaceFlinger"
```

---

## Task 4: Screenshot Capture with PNG Validation

**Files:**
- Modify: `backend/app/adb.py`
- Modify: `backend/tests/test_adb.py`

这是一个关键 task。已知 `screencap` 有时会在 stdout 中混入 warning 文本（例如设备安全提示），导致输出的前几个字节不是 PNG magic bytes。必须检测并处理。

**Step 1: Write the failing tests**

```python
# append to backend/tests/test_adb.py
from app.adb import capture_screen, get_screen_size

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

def test_capture_screen_returns_valid_png():
    fake_png = PNG_MAGIC + b"\x00" * 100
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_png
        )
        data = capture_screen("DEVICE1", "12345")
    assert data[:8] == PNG_MAGIC

def test_capture_screen_strips_warning_prefix():
    """screencap sometimes outputs warning text before PNG data."""
    warning = b"WARNING: linker: libskia.so: is not a prelinked library\n"
    fake_png = PNG_MAGIC + b"\x00" * 100
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=warning + fake_png
        )
        data = capture_screen("DEVICE1", "12345")
    assert data[:8] == PNG_MAGIC

def test_capture_screen_raises_on_no_png():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b"some garbage output"
        )
        try:
            capture_screen("DEVICE1", "12345")
            assert False, "Should have raised"
        except AdbError as e:
            assert "valid PNG" in str(e) or "PNG" in str(e)

def test_capture_screen_raises_on_empty():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=b""
        )
        try:
            capture_screen("DEVICE1", "12345")
            assert False, "Should have raised"
        except AdbError as e:
            assert "empty" in str(e).lower()

def test_get_screen_size():
    fake_output = "Physical size: 1080x2400\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[], returncode=0, stdout=fake_output
        )
        w, h = get_screen_size("DEVICE1")
    assert w == 1080
    assert h == 2400
```

**Step 2: Implement capture_screen and get_screen_size**

```python
# add to backend/app/adb.py

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

def capture_screen(device_id: str, display_id: str) -> bytes:
    """Capture a PNG screenshot. Strips any warning text before PNG header."""
    try:
        result = subprocess.run(
            ["adb", "-s", device_id, "exec-out", "screencap", "-p", "-d", display_id],
            capture_output=True,
            timeout=10,
        )
    except FileNotFoundError:
        raise AdbError("adb not found.")
    except subprocess.TimeoutExpired:
        raise AdbError("screencap timed out")

    raw = result.stdout
    if not raw:
        raise AdbError("screencap returned empty data")

    # Find PNG magic bytes — screencap may prefix warnings
    png_offset = raw.find(PNG_MAGIC)
    if png_offset == -1:
        raise AdbError(
            f"screencap did not return valid PNG data "
            f"(got {len(raw)} bytes, first 100: {raw[:100]!r})"
        )
    if png_offset > 0:
        # Log would go here in production; for now just strip
        pass
    return raw[png_offset:]

def get_screen_size(device_id: str) -> tuple[int, int]:
    """Return (width, height) of the device screen."""
    result = _run(["-s", device_id, "shell", "wm", "size"])
    match = re.search(r"(\d+)x(\d+)", result.stdout)
    if not match:
        raise AdbError(f"Could not parse screen size: {result.stdout}")
    return int(match.group(1)), int(match.group(2))
```

**Step 3: Run tests**

```bash
python -m pytest tests/test_adb.py -v
# Expected: all passed
```

**Step 4: Commit**

```bash
git add backend/app/adb.py backend/tests/test_adb.py
git commit -m "feat: add screenshot capture with PNG validation and warning stripping"
```

---

## Task 5: Tap Execution

**Files:**
- Modify: `backend/app/adb.py`
- Modify: `backend/tests/test_adb.py`

**Step 1: Write the failing test**

```python
# append to backend/tests/test_adb.py
from app.adb import send_tap

def test_send_tap_calls_adb_input():
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="")
        send_tap("DEVICE1", 540, 1200)
    mock_run.assert_called_once()
    call_args = mock_run.call_args[0][0]
    assert "input" in call_args
    assert "tap" in call_args
    assert "540" in call_args
    assert "1200" in call_args
```

**Step 2: Implement send_tap**

```python
# add to backend/app/adb.py

def send_tap(device_id: str, x: int, y: int) -> None:
    """Send a tap event to the device at (x, y)."""
    _run(["-s", device_id, "shell", "input", "tap", str(x), str(y)])
```

**Step 3: Run tests**

```bash
python -m pytest tests/test_adb.py -v
# Expected: all passed
```

**Step 4: Commit**

```bash
git add backend/app/adb.py backend/tests/test_adb.py
git commit -m "feat: add tap execution via adb input"
```

---

## Task 6: FastAPI REST Endpoints

**Files:**
- Modify: `backend/app/main.py`
- Create: `backend/tests/test_api.py`

所有通信走 HTTP。截图是 GET（返回 image/png），点击是 POST（JSON body）。

**Step 1: Write the failing tests**

```python
# backend/tests/test_api.py
import pytest
from unittest.mock import patch
from httpx import AsyncClient, ASGITransport
from app.main import app

PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

@pytest.mark.anyio
async def test_health():
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        resp = await client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"

@pytest.mark.anyio
async def test_get_devices():
    with patch("app.main.adb.list_devices", return_value=["ABC123"]):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/devices")
    assert resp.status_code == 200
    assert resp.json() == {"devices": ["ABC123"]}

@pytest.mark.anyio
async def test_get_displays():
    displays = [{"id": "123", "name": "HWC display 0"}]
    with patch("app.main.adb.list_displays", return_value=displays):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/devices/ABC123/displays")
    assert resp.status_code == 200
    assert resp.json()["displays"] == displays

@pytest.mark.anyio
async def test_get_screen_size():
    with patch("app.main.adb.get_screen_size", return_value=(1080, 2400)):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/devices/ABC123/screen-size")
    assert resp.status_code == 200
    assert resp.json() == {"width": 1080, "height": 2400}

@pytest.mark.anyio
async def test_get_screenshot():
    fake_png = PNG_MAGIC + b"\x00" * 100
    with patch("app.main.adb.capture_screen", return_value=fake_png):
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/api/devices/ABC123/screenshot?display_id=123")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "image/png"

@pytest.mark.anyio
async def test_post_tap():
    with patch("app.main.adb.send_tap") as mock_tap:
        transport = ASGITransport(app=app)
        async with AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/devices/ABC123/tap",
                json={"x": 540, "y": 1200},
            )
    assert resp.status_code == 200
    mock_tap.assert_called_once_with("ABC123", 540, 1200)
```

**Step 2: Implement endpoints**

```python
# backend/app/main.py
import logging
from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from app import adb

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="Duolingo Mirror")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

class TapRequest(BaseModel):
    x: int
    y: int

@app.get("/health")
async def health():
    return {"status": "ok"}

@app.get("/api/devices")
async def get_devices():
    devices = adb.list_devices()
    logger.info(f"Found {len(devices)} device(s): {devices}")
    return {"devices": devices}

@app.get("/api/devices/{device_id}/displays")
async def get_displays(device_id: str):
    displays = adb.list_displays(device_id)
    logger.info(f"Device {device_id}: {len(displays)} display(s)")
    return {"displays": displays}

@app.get("/api/devices/{device_id}/screen-size")
async def get_screen_size(device_id: str):
    w, h = adb.get_screen_size(device_id)
    return {"width": w, "height": h}

@app.get("/api/devices/{device_id}/screenshot")
async def get_screenshot(device_id: str, display_id: str):
    data = adb.capture_screen(device_id, display_id)
    logger.info(f"Screenshot: {len(data)} bytes from display {display_id}")
    return Response(
        content=data,
        media_type="image/png",
        headers={"Cache-Control": "no-cache"},
    )

@app.post("/api/devices/{device_id}/tap")
async def post_tap(device_id: str, body: TapRequest):
    logger.info(f"Tap: ({body.x}, {body.y}) on {device_id}")
    adb.send_tap(device_id, body.x, body.y)
    return {"status": "ok"}
```

**Step 3: Run tests**

```bash
python -m pytest tests/ -v
# Expected: all passed
```

**Step 4: Commit**

```bash
git add backend/
git commit -m "feat: add REST API endpoints (all HTTP, no WebSocket)"
```

---

## Task 7: Frontend Project Scaffold

**Files:**
- Create: `frontend/` (via Vite scaffold)

**Step 1: Create React + TypeScript project**

```bash
npm create vite@latest frontend -- --template react-ts
cd frontend
npm install
```

**Step 2: Configure proxy for backend**

```typescript
// frontend/vite.config.ts
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'

export default defineConfig({
  plugins: [react()],
  server: {
    proxy: {
      '/api': 'http://localhost:8000',
    },
  },
})
```

注意：只需要代理 `/api`，不需要 WebSocket 代理。

**Step 3: Verify dev server works**

```bash
npm run dev
# Visit http://localhost:5173 — should show Vite + React page
```

**Step 4: Commit**

```bash
git add frontend/
git commit -m "feat: scaffold React + Vite frontend with API proxy"
```

---

## Task 8: API Client + Device & Display Selection UI

**Files:**
- Create: `frontend/src/api.ts`
- Modify: `frontend/src/App.tsx`

**Step 1: Create API client**

```typescript
// frontend/src/api.ts
export async function getDevices(): Promise<string[]> {
  const resp = await fetch("/api/devices");
  const data = await resp.json();
  return data.devices;
}

export interface DisplayInfo {
  id: string;
  name: string;
}

export async function getDisplays(deviceId: string): Promise<DisplayInfo[]> {
  const resp = await fetch(`/api/devices/${deviceId}/displays`);
  const data = await resp.json();
  return data.displays;
}

export async function getScreenSize(
  deviceId: string
): Promise<{ width: number; height: number }> {
  const resp = await fetch(`/api/devices/${deviceId}/screen-size`);
  return resp.json();
}

export function screenshotUrl(deviceId: string, displayId: string): string {
  return `/api/devices/${deviceId}/screenshot?display_id=${displayId}`;
}

export async function sendTap(
  deviceId: string,
  x: number,
  y: number
): Promise<void> {
  await fetch(`/api/devices/${deviceId}/tap`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ x, y }),
  });
}
```

**Step 2: Write App.tsx with device/display selection**

```tsx
// frontend/src/App.tsx
import { useEffect, useState } from "react";
import { getDevices, getDisplays, type DisplayInfo } from "./api";
import ScreenMirror from "./ScreenMirror";

function App() {
  const [devices, setDevices] = useState<string[]>([]);
  const [selectedDevice, setSelectedDevice] = useState("");
  const [displays, setDisplays] = useState<DisplayInfo[]>([]);
  const [selectedDisplay, setSelectedDisplay] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    getDevices()
      .then((devs) => {
        setDevices(devs);
        if (devs.length === 1) setSelectedDevice(devs[0]);
      })
      .catch((e) => setError(`Failed to get devices: ${e.message}`));
  }, []);

  useEffect(() => {
    if (!selectedDevice) return;
    getDisplays(selectedDevice)
      .then((disps) => {
        setDisplays(disps);
        if (disps.length > 0) setSelectedDisplay(disps[0].id);
      })
      .catch((e) => setError(`Failed to get displays: ${e.message}`));
  }, [selectedDevice]);

  return (
    <div style={{ padding: 20, fontFamily: "system-ui" }}>
      <h1>Duolingo Mirror</h1>
      {error && <p style={{ color: "red" }}>{error}</p>}

      <div style={{ marginBottom: 16 }}>
        <label>Device: </label>
        <select
          value={selectedDevice}
          onChange={(e) => setSelectedDevice(e.target.value)}
        >
          <option value="">-- select --</option>
          {devices.map((d) => (
            <option key={d} value={d}>{d}</option>
          ))}
        </select>
      </div>

      <div style={{ marginBottom: 16 }}>
        <label>Display: </label>
        <select
          value={selectedDisplay}
          onChange={(e) => setSelectedDisplay(e.target.value)}
        >
          {displays.map((d) => (
            <option key={d.id} value={d.id}>
              {d.name} ({d.id})
            </option>
          ))}
        </select>
      </div>

      {selectedDevice && selectedDisplay && (
        <ScreenMirror
          deviceId={selectedDevice}
          displayId={selectedDisplay}
        />
      )}
    </div>
  );
}

export default App;
```

**Step 3: Create placeholder ScreenMirror**

```tsx
// frontend/src/ScreenMirror.tsx
export default function ScreenMirror({
  deviceId,
  displayId,
}: {
  deviceId: string;
  displayId: string;
}) {
  return <p>Stream will appear here for {deviceId} display {displayId}</p>;
}
```

**Step 4: Verify in browser**

```bash
# Backend on :8000, frontend on :5173
# Open http://localhost:5173, should see device dropdown
```

**Step 5: Commit**

```bash
git add frontend/src/
git commit -m "feat: add device/display selection UI and API client"
```

---

## Task 9: Screen Mirror Component (HTTP Polling + Click-to-Tap)

**Files:**
- Modify: `frontend/src/ScreenMirror.tsx`

这是最核心的 UI 组件。实现逻辑：
1. 用 `setInterval` 定时请求 `GET /api/.../screenshot` 获取最新帧
2. 把返回的 PNG 显示为 `<img>` 的 src（通过 blob URL）
3. 点击 `<img>` 时计算坐标比例，`POST /api/.../tap` 发送到后端

**Step 1: Implement ScreenMirror**

```tsx
// frontend/src/ScreenMirror.tsx
import { useEffect, useRef, useState, useCallback } from "react";
import { getScreenSize, screenshotUrl, sendTap } from "./api";

interface Props {
  deviceId: string;
  displayId: string;
}

export default function ScreenMirror({ deviceId, displayId }: Props) {
  const imgRef = useRef<HTMLImageElement>(null);
  const [status, setStatus] = useState<"loading" | "ok" | "error">("loading");
  const [screenSize, setScreenSize] = useState<{
    width: number;
    height: number;
  } | null>(null);

  // Get device screen size for coordinate mapping
  useEffect(() => {
    getScreenSize(deviceId).then(setScreenSize);
  }, [deviceId]);

  // Polling loop: fetch screenshot every 500ms
  useEffect(() => {
    let active = true;
    let blobUrl = "";

    async function fetchFrame() {
      try {
        const url = screenshotUrl(deviceId, displayId);
        const resp = await fetch(url);
        if (!resp.ok) throw new Error(`HTTP ${resp.status}`);
        const blob = await resp.blob();
        const newUrl = URL.createObjectURL(blob);
        if (!active) {
          URL.revokeObjectURL(newUrl);
          return;
        }
        if (blobUrl) URL.revokeObjectURL(blobUrl);
        blobUrl = newUrl;
        if (imgRef.current) imgRef.current.src = newUrl;
        setStatus("ok");
      } catch {
        if (active) setStatus("error");
      }
    }

    fetchFrame();
    const interval = setInterval(fetchFrame, 500);

    return () => {
      active = false;
      clearInterval(interval);
      if (blobUrl) URL.revokeObjectURL(blobUrl);
    };
  }, [deviceId, displayId]);

  // Click handler: map browser coords to device coords, POST tap
  const handleClick = useCallback(
    async (e: React.MouseEvent<HTMLImageElement>) => {
      if (!screenSize || !imgRef.current) return;
      const rect = imgRef.current.getBoundingClientRect();

      const scaleX = screenSize.width / rect.width;
      const scaleY = screenSize.height / rect.height;
      const deviceX = Math.round((e.clientX - rect.left) * scaleX);
      const deviceY = Math.round((e.clientY - rect.top) * scaleY);

      await sendTap(deviceId, deviceX, deviceY);

      // Immediately fetch a new frame after tap
      try {
        const url = screenshotUrl(deviceId, displayId);
        const resp = await fetch(url);
        if (resp.ok) {
          const blob = await resp.blob();
          if (imgRef.current) {
            imgRef.current.src = URL.createObjectURL(blob);
          }
        }
      } catch {
        // polling will catch up
      }
    },
    [deviceId, displayId, screenSize]
  );

  return (
    <div>
      <div style={{ marginBottom: 8, fontSize: 14, color: "#666" }}>
        Status: {status}
        {screenSize && ` | Device: ${screenSize.width}×${screenSize.height}`}
      </div>
      <img
        ref={imgRef}
        onClick={handleClick}
        style={{
          maxWidth: "100%",
          maxHeight: "80vh",
          cursor: "crosshair",
          border: "1px solid #ccc",
          display: status === "loading" ? "none" : "block",
        }}
        alt="Phone screen"
      />
      {status === "loading" && <p>Loading first frame...</p>}
      {status === "error" && (
        <p style={{ color: "red" }}>
          Failed to fetch screenshot. Is the backend running?
        </p>
      )}
    </div>
  );
}
```

**Step 2: End-to-end manual test**

```bash
# Terminal 1: backend
cd backend && source .venv/bin/activate && uvicorn app.main:app --host 0.0.0.0 --port 8000

# Terminal 2: frontend
cd frontend && npm run dev

# Browser: http://localhost:5173
# 1. Device dropdown populated
# 2. Select device → display dropdown populated
# 3. Screen appears and refreshes every 500ms
# 4. Click on screen → phone receives tap → screen updates
# 5. Open DevTools Network tab — should see periodic GET requests + POST on click
```

**Step 3: Commit**

```bash
git add frontend/src/ScreenMirror.tsx
git commit -m "feat: screen mirror with HTTP polling and click-to-tap POST"
```

---

## Task 10: Startup Script + README

**Files:**
- Create: `start.sh`
- Modify: `README.md`

**Step 1: Create startup script**

```bash
#!/usr/bin/env bash
# start.sh — Start both backend and frontend for local development
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

echo "Starting backend..."
cd "$ROOT_DIR/backend"
# Activate venv (works for both uv and pip-created venvs)
source .venv/bin/activate
uvicorn app.main:app --host 0.0.0.0 --port 8000 &
BACKEND_PID=$!

echo "Starting frontend..."
cd "$ROOT_DIR/frontend"
npm run dev &
FRONTEND_PID=$!

echo ""
echo "Backend:  http://localhost:8000"
echo "Frontend: http://localhost:5173"
echo ""
echo "Press Ctrl+C to stop both."

trap "kill $BACKEND_PID $FRONTEND_PID 2>/dev/null; exit" INT TERM
wait
```

**Step 2: Update README**

Update README.md with:
- Prerequisites (Python 3.11+, Node 18+, adb, Android phone with USB debugging)
- Quick start (`pip install`, `npm install`, `./start.sh`)
- How it works (HTTP polling for screenshots, HTTP POST for taps)
- Known limitations (副 display tap 可能不生效, screencap 速度限制帧率)

**Step 3: Commit**

```bash
chmod +x start.sh
git add start.sh README.md
git commit -m "feat: add startup script and update README"
```

---

## 风险总结

| 风险 | 严重性 | Phase 1 策略 |
|------|--------|-------------|
| `screencap` stdout 混入 warning 文本 | 高 | Task 4 已处理：查找 PNG magic bytes，跳过前缀 |
| `screencap` 太慢（>500ms/帧） | 中 | 可接受，500ms 轮询间隔兜底。后续可换 minicap/scrcpy |
| `dumpsys SurfaceFlinger` 输出格式因设备不同 | 中 | 宽松正则匹配，遇到新格式再适配 |
| 副 display 的 `input tap` 不生效 | 低 | Phase 1 标记为尽力支持，不阻塞验收 |
| `wm size` vs `screencap` 分辨率不一致 | 中 | 主 display 用 `wm size`；后续可从 PNG 头读取实际尺寸 |
| HTTP 轮询延迟比 WebSocket 高 | 低 | Phase 1 可接受，Phase 1.5 再考虑升级 |

## 可选增强（不在 Phase 1 范围内）

| 增强 | 触发条件 | 方案 |
|------|----------|------|
| WebSocket 推帧 | HTTP 轮询延迟不可接受 | 后端 background task 周期截图 + WS 推送 |
| 从 PNG 头读取分辨率 | 副 display 坐标映射不准 | 解析 IHDR chunk 获取 width/height |
| 自动重连 | 设备断连后恢复 | 前端轮询检测 + 重新初始化 |
| 帧率控制 UI | 用户想调整 | 前端 slider 控制 polling interval |

## 已确认的技术决策

| 决策 | 结论 |
|------|------|
| 轮询间隔 | 500ms（300ms 对部分设备 adb 压力偏大） |
| Python 版本 | 3.11+ |
| Node 版本 | 18+ |
| 端口 | 后端 8000，前端 5173 |
| 包管理 | 优先 uv，否则 pip + venv |
| 主 display 判定 | 默认选第一个 active display；拿不到 active 信息则退回列表第一个 |
