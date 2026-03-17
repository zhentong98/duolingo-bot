from __future__ import annotations

import binascii
import re
import struct
import subprocess
from typing import Any

PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class AdbError(RuntimeError):
    """Raised when an adb command fails or returns invalid data."""


def _run_text(args: list[str], timeout: float = 10) -> str:
    try:
        result = subprocess.run(
            ["adb", *args],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise AdbError("adb not found. Install Android Platform Tools.") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbError(f"adb command timed out: {' '.join(args)}") from exc

    if result.returncode != 0:
        stderr = (result.stderr or "").strip()
        stdout = (result.stdout or "").strip()
        message = stderr or stdout or f"adb command failed: {' '.join(args)}"
        raise AdbError(message)
    return result.stdout


def _run_bytes(args: list[str], timeout: float = 10) -> bytes:
    try:
        result = subprocess.run(
            ["adb", *args],
            capture_output=True,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise AdbError("adb not found. Install Android Platform Tools.") from exc
    except subprocess.TimeoutExpired as exc:
        raise AdbError(f"adb command timed out: {' '.join(args)}") from exc

    if result.returncode != 0:
        stderr = result.stderr.decode("utf-8", errors="replace").strip()
        stdout = result.stdout.decode("utf-8", errors="replace").strip()
        message = stderr or stdout or f"adb command failed: {' '.join(args)}"
        raise AdbError(message)
    return result.stdout


def list_devices() -> list[str]:
    output = _run_text(["devices"])
    devices: list[str] = []
    for line in output.strip().splitlines()[1:]:
        parts = line.split("\t")
        if len(parts) == 2 and parts[1] == "device":
            devices.append(parts[0])
    return devices


def list_displays(device_id: str) -> list[dict[str, Any]]:
    output = _run_text(["-s", device_id, "shell", "dumpsys", "SurfaceFlinger", "--display-id"])
    displays: list[dict[str, Any]] = []
    for match in re.finditer(r"Display (\d+) \(([^)]+)\):([^\n]*)", output):
        tail = match.group(3)
        is_active = "active" in tail.split("config")[0] if "config" in tail else "active" in tail
        displays.append(
            {
                "id": match.group(1),
                "name": match.group(2),
                "is_active": is_active,
            }
        )
    displays.sort(key=lambda item: (not item["is_active"]))
    return displays


def map_input_display_id(device_id: str, surface_display_id: str) -> str:
    output = _run_text(["-s", device_id, "shell", "dumpsys", "display"])
    pattern = re.compile(
        rf"displayId=(\d+), uniqueId='local:{re.escape(surface_display_id)}'",
        re.MULTILINE,
    )
    match = pattern.search(output)
    if match:
        return match.group(1)

    viewport_pattern = re.compile(
        rf"displayId=(\d+), uniqueId='local:{re.escape(surface_display_id)}'",
        re.MULTILINE,
    )
    match = viewport_pattern.search(output)
    if match:
        return match.group(1)

    displays = list_displays(device_id)
    if displays and displays[0]["id"] == surface_display_id:
        return "0"
    raise AdbError(f"Could not map display ID for input: {surface_display_id}")


def get_screen_size(device_id: str, display_id: str | None = None) -> tuple[int, int]:
    if display_id is not None:
        displays = list_displays(device_id)
        if displays:
            primary_id = displays[0]["id"]
            if display_id != primary_id:
                width, height = get_png_size(capture_screen(device_id, display_id))
                return width, height

    output = _run_text(["-s", device_id, "shell", "wm", "size"])
    match = re.search(r"Physical size:\s*(\d+)x(\d+)", output)
    if not match:
        match = re.search(r"(\d+)x(\d+)", output)
    if not match:
        raise AdbError(f"Could not parse screen size: {output.strip()}")
    return int(match.group(1)), int(match.group(2))


def extract_png_bytes(raw: bytes) -> bytes:
    index = raw.find(PNG_SIGNATURE)
    if index < 0:
        preview = raw[:120].decode("utf-8", errors="replace").strip()
        if preview:
            raise AdbError(f"screencap did not return PNG data: {preview}")
        raise AdbError("screencap did not return PNG data")
    return raw[index:]


def get_png_size(png_bytes: bytes) -> tuple[int, int]:
    cleaned = extract_png_bytes(png_bytes)
    if len(cleaned) < 24:
        raise AdbError("PNG data too short")
    if cleaned[12:16] != b"IHDR":
        raise AdbError("PNG header missing IHDR chunk")
    width, height = struct.unpack(">II", cleaned[16:24])
    return width, height


def capture_screen(device_id: str, display_id: str) -> bytes:
    raw = _run_bytes(
        ["-s", device_id, "exec-out", "screencap", "-p", "-d", display_id],
        timeout=15,
    )
    cleaned = extract_png_bytes(raw)
    if not cleaned.startswith(PNG_SIGNATURE):
        raise AdbError("Screenshot data is not a valid PNG")
    return cleaned


def send_tap(device_id: str, x: int, y: int, display_id: str | None = None) -> None:
    args = ["-s", device_id, "shell", "input"]
    if display_id is not None:
        args.extend(["-d", map_input_display_id(device_id, display_id)])
    args.extend(["tap", str(x), str(y)])
    _run_text(args)
