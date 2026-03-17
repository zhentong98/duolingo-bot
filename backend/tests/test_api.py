from unittest.mock import patch

from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_get_devices() -> None:
    with patch("app.main.adb.list_devices", return_value=["ABC123"]):
        response = client.get("/api/devices")
    assert response.status_code == 200
    assert response.json() == {"devices": ["ABC123"]}


def test_get_displays() -> None:
    displays = [{"id": "123", "name": "HWC display 0", "is_active": True}]
    with patch("app.main.adb.list_displays", return_value=displays):
        response = client.get("/api/devices/ABC123/displays")
    assert response.status_code == 200
    assert response.json() == {"displays": displays}


def test_get_screen_size() -> None:
    with patch("app.main.adb.get_screen_size", return_value=(1080, 2400)):
        response = client.get("/api/devices/ABC123/screen-size?display_id=123")
    assert response.status_code == 200
    assert response.json() == {"width": 1080, "height": 2400}


def test_get_screenshot() -> None:
    fake_png = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    with patch("app.main.adb.capture_screen", return_value=fake_png):
        response = client.get("/api/devices/ABC123/screenshot?display_id=123")
    assert response.status_code == 200
    assert response.headers["content-type"] == "image/png"


def test_post_tap() -> None:
    with patch("app.main.adb.send_tap") as mock_tap:
        response = client.post(
            "/api/devices/ABC123/tap",
            json={"x": 50, "y": 80, "display_id": "123"},
        )
    assert response.status_code == 200
    mock_tap.assert_called_once_with("ABC123", 50, 80, "123")
