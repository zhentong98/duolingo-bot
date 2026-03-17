import subprocess
from unittest.mock import patch

from app.adb import (
    AdbError,
    capture_screen,
    extract_png_bytes,
    get_png_size,
    get_screen_size,
    list_devices,
    list_displays,
    map_input_display_id,
    send_tap,
)

PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n"
    b"\x00\x00\x00\rIHDR"
    b"\x00\x00\x04\x38\x00\x00\t\xd8"
    b"\x08\x06\x00\x00\x00"
)


def test_list_devices_returns_device_ids() -> None:
    fake_output = "List of devices attached\nABC123\tdevice\nXYZ789\tdevice\n\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout=fake_output)
        assert list_devices() == ["ABC123", "XYZ789"]


def test_list_devices_ignores_unauthorized() -> None:
    fake_output = "List of devices attached\nABC123\tunauthorized\n\n"
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout=fake_output)
        assert list_devices() == []


def test_list_displays_active_display_first() -> None:
    fake_output = (
        "Display 111 (HWC display 0): port=0 pnpId=BOE config=0\n"
        "Display 222 (HWC display 1): port=1 pnpId=SEC active config=0\n"
    )
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout=fake_output)
        displays = list_displays("DEVICE1")
    assert displays[0]["id"] == "222"
    assert displays[0]["is_active"] is True


def test_extract_png_bytes_skips_warning_prefix() -> None:
    raw = b"[Warning] Multiple displays were found\n" + PNG_BYTES
    assert extract_png_bytes(raw).startswith(b"\x89PNG")


def test_extract_png_bytes_raises_without_png_signature() -> None:
    try:
        extract_png_bytes(b"plain text")
        assert False, "expected AdbError"
    except AdbError as exc:
        assert "did not return PNG" in str(exc)


def test_capture_screen_returns_clean_png_bytes() -> None:
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout=b"[Warning] prefix\n" + PNG_BYTES,
            stderr=b"",
        )
        data = capture_screen("DEVICE1", "123")
    assert data.startswith(b"\x89PNG")


def test_get_png_size_reads_dimensions() -> None:
    width, height = get_png_size(PNG_BYTES)
    assert width == 1080
    assert height == 2520


def test_get_screen_size_uses_wm_size_for_primary_display() -> None:
    with patch("app.adb.list_displays", return_value=[{"id": "111", "is_active": True}]), patch(
        "subprocess.run"
    ) as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="Physical size: 1080x2400\n",
        )
        assert get_screen_size("DEVICE1", "111") == (1080, 2400)


def test_map_input_display_id_returns_logical_display_id() -> None:
    fake_output = (
        "mViewports=[DisplayViewport{type=INTERNAL, valid=true, isActive=true, "
        "displayId=0, uniqueId='local:4633128672291735937', physicalPort=129}]\n"
    )
    with patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout=fake_output)
        assert map_input_display_id("DEVICE1", "4633128672291735937") == "0"


def test_send_tap_uses_display_id_when_provided() -> None:
    with patch("app.adb.map_input_display_id", return_value="1"), patch("subprocess.run") as mock_run:
        mock_run.return_value = subprocess.CompletedProcess(args=[], returncode=0, stdout="")
        send_tap("DEVICE1", 12, 34, "567")
    call_args = mock_run.call_args[0][0]
    assert call_args == ["adb", "-s", "DEVICE1", "shell", "input", "-d", "1", "tap", "12", "34"]
