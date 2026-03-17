import { useEffect, useRef, useState } from "react";

import { getScreenSize, postTap } from "./api";

interface ScreenMirrorProps {
  deviceId: string;
  displayId: string;
}

type MirrorStatus = "idle" | "loading" | "connected" | "error";

export default function ScreenMirror({ deviceId, displayId }: ScreenMirrorProps) {
  const imgRef = useRef<HTMLImageElement>(null);
  const timeoutRef = useRef<number | null>(null);
  const inFlightRef = useRef(false);
  const [status, setStatus] = useState<MirrorStatus>("loading");
  const [screenSize, setScreenSize] = useState<{ width: number; height: number } | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let ignore = false;
    setScreenSize(null);
    getScreenSize(deviceId, displayId)
      .then((size) => {
        if (!ignore) {
          setScreenSize(size);
        }
      })
      .catch((reason: unknown) => {
        if (!ignore) {
          setError(String(reason));
          setStatus("error");
        }
      });
    return () => {
      ignore = true;
    };
  }, [deviceId, displayId]);

  useEffect(() => {
    let cancelled = false;

    async function refreshFrame() {
      if (inFlightRef.current) {
        return;
      }

      inFlightRef.current = true;
      setStatus((value) => (value === "connected" ? value : "loading"));
      try {
        const response = await fetch(
          `/api/devices/${deviceId}/screenshot?display_id=${encodeURIComponent(displayId)}`,
          {
            cache: "no-store",
          },
        );
        if (!response.ok) {
          throw new Error(await response.text());
        }

        const blob = await response.blob();
        if (cancelled || !imgRef.current) {
          return;
        }

        const nextUrl = URL.createObjectURL(blob);
        const previousUrl = imgRef.current.dataset.objectUrl;
        imgRef.current.src = nextUrl;
        imgRef.current.dataset.objectUrl = nextUrl;
        if (previousUrl) {
          URL.revokeObjectURL(previousUrl);
        }
        setError("");
        setStatus("connected");
      } catch (reason: unknown) {
        if (!cancelled) {
          setError(String(reason));
          setStatus("error");
        }
      } finally {
        inFlightRef.current = false;
        if (!cancelled) {
          timeoutRef.current = window.setTimeout(() => {
            void refreshFrame();
          }, 500);
        }
      }
    }

    void refreshFrame();

    return () => {
      cancelled = true;
      if (timeoutRef.current !== null) {
        window.clearTimeout(timeoutRef.current);
      }
      if (imgRef.current?.dataset.objectUrl) {
        URL.revokeObjectURL(imgRef.current.dataset.objectUrl);
      }
    };
  }, [deviceId, displayId]);

  async function handleClick(event: React.MouseEvent<HTMLImageElement>) {
    if (!imgRef.current || !screenSize) {
      return;
    }

    const rect = imgRef.current.getBoundingClientRect();
    const x = Math.round(((event.clientX - rect.left) / rect.width) * screenSize.width);
    const y = Math.round(((event.clientY - rect.top) / rect.height) * screenSize.height);

    try {
      await postTap(deviceId, { x, y, display_id: displayId });
      const response = await fetch(
        `/api/devices/${deviceId}/screenshot?display_id=${encodeURIComponent(displayId)}`,
        {
          cache: "no-store",
        },
      );
      if (!response.ok) {
        throw new Error(await response.text());
      }
      const blob = await response.blob();
      if (!imgRef.current) {
        return;
      }
      const nextUrl = URL.createObjectURL(blob);
      const previousUrl = imgRef.current.dataset.objectUrl;
      imgRef.current.src = nextUrl;
      imgRef.current.dataset.objectUrl = nextUrl;
      if (previousUrl) {
        URL.revokeObjectURL(previousUrl);
      }
    } catch (reason: unknown) {
      setError(String(reason));
      setStatus("error");
    }
  }

  return (
    <section className="mirror">
      <div className="mirror-meta">
        <span>Status: {status}</span>
        {screenSize ? (
          <span>
            Display: {screenSize.width} x {screenSize.height}
          </span>
        ) : null}
      </div>
      <div className="mirror-frame">
        <img ref={imgRef} alt="Android screen mirror" onClick={handleClick} />
      </div>
      {error ? <p className="error">{error}</p> : null}
    </section>
  );
}
