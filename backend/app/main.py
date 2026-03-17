from __future__ import annotations

import time

from fastapi import FastAPI, HTTPException, Query, Response
from pydantic import BaseModel

from app import adb

app = FastAPI(title="duolingo-bot")


class TapRequest(BaseModel):
    x: int
    y: int
    display_id: str | None = None


def _handle_adb_error(exc: adb.AdbError) -> HTTPException:
    return HTTPException(status_code=400, detail=str(exc))


@app.get("/health")
async def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/api/devices")
async def get_devices() -> dict[str, list[str]]:
    try:
        return {"devices": adb.list_devices()}
    except adb.AdbError as exc:
        raise _handle_adb_error(exc) from exc


@app.get("/api/devices/{device_id}/displays")
async def get_displays(device_id: str) -> dict[str, list[dict[str, object]]]:
    try:
        return {"displays": adb.list_displays(device_id)}
    except adb.AdbError as exc:
        raise _handle_adb_error(exc) from exc


@app.get("/api/devices/{device_id}/screen-size")
async def get_screen_size(
    device_id: str,
    display_id: str | None = Query(default=None),
) -> dict[str, int]:
    try:
        width, height = adb.get_screen_size(device_id, display_id)
        return {"width": width, "height": height}
    except adb.AdbError as exc:
        raise _handle_adb_error(exc) from exc


@app.get("/api/devices/{device_id}/screenshot")
async def get_screenshot(device_id: str, display_id: str) -> Response:
    started = time.perf_counter()
    try:
        png_bytes = adb.capture_screen(device_id, display_id)
    except adb.AdbError as exc:
        raise _handle_adb_error(exc) from exc

    duration_ms = int((time.perf_counter() - started) * 1000)
    return Response(
        content=png_bytes,
        media_type="image/png",
        headers={
            "Cache-Control": "no-store",
            "X-Capture-Duration-Ms": str(duration_ms),
        },
    )


@app.post("/api/devices/{device_id}/tap")
async def post_tap(device_id: str, body: TapRequest) -> dict[str, str]:
    try:
        adb.send_tap(device_id, body.x, body.y, body.display_id)
        return {"status": "ok"}
    except adb.AdbError as exc:
        raise _handle_adb_error(exc) from exc
