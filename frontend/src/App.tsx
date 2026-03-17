import { useEffect, useState } from "react";

import { DisplayInfo, getDevices, getDisplays } from "./api";
import ScreenMirror from "./ScreenMirror";

export default function App() {
  const [devices, setDevices] = useState<string[]>([]);
  const [selectedDevice, setSelectedDevice] = useState("");
  const [displays, setDisplays] = useState<DisplayInfo[]>([]);
  const [selectedDisplay, setSelectedDisplay] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;
    getDevices()
      .then((deviceIds) => {
        if (ignore) {
          return;
        }
        setDevices(deviceIds);
        if (deviceIds.length > 0) {
          setSelectedDevice(deviceIds[0]);
        }
      })
      .catch((reason: unknown) => {
        if (!ignore) {
          setError(String(reason));
        }
      });
    return () => {
      ignore = true;
    };
  }, []);

  useEffect(() => {
    if (!selectedDevice) {
      setDisplays([]);
      setSelectedDisplay("");
      return;
    }

    let ignore = false;
    getDisplays(selectedDevice)
      .then((nextDisplays) => {
        if (ignore) {
          return;
        }
        setDisplays(nextDisplays);
        setSelectedDisplay(nextDisplays[0]?.id ?? "");
      })
      .catch((reason: unknown) => {
        if (!ignore) {
          setError(String(reason));
        }
      });

    return () => {
      ignore = true;
    };
  }, [selectedDevice]);

  return (
    <main className="page">
      <header className="hero">
        <p className="eyebrow">duolingo-bot</p>
        <h1>Android Screen Mirror MVP</h1>
        <p className="lede">
          Mirror a connected Android device into the browser and send taps back through adb.
        </p>
      </header>

      <section className="panel controls">
        <label>
          <span>Device</span>
          <select value={selectedDevice} onChange={(event) => setSelectedDevice(event.target.value)}>
            <option value="">Select a device</option>
            {devices.map((deviceId) => (
              <option key={deviceId} value={deviceId}>
                {deviceId}
              </option>
            ))}
          </select>
        </label>

        <label>
          <span>Display</span>
          <select
            value={selectedDisplay}
            onChange={(event) => setSelectedDisplay(event.target.value)}
            disabled={!selectedDevice || displays.length === 0}
          >
            <option value="">Select a display</option>
            {displays.map((display) => (
              <option key={display.id} value={display.id}>
                {display.name} ({display.is_active ? "active" : "secondary"})
              </option>
            ))}
          </select>
        </label>
      </section>

      {error ? <p className="error panel">{error}</p> : null}

      {selectedDevice && selectedDisplay ? (
        <div className="panel">
          <ScreenMirror deviceId={selectedDevice} displayId={selectedDisplay} />
        </div>
      ) : (
        <div className="panel hint">Connect a device and choose a display to start mirroring.</div>
      )}
    </main>
  );
}
