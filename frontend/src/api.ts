export interface DisplayInfo {
  id: string;
  name: string;
  is_active: boolean;
}

export async function getDevices(): Promise<string[]> {
  const response = await fetch("/api/devices");
  if (!response.ok) {
    throw new Error(await response.text());
  }
  const data = await response.json();
  return data.devices;
}

export async function getDisplays(deviceId: string): Promise<DisplayInfo[]> {
  const response = await fetch(`/api/devices/${deviceId}/displays`);
  if (!response.ok) {
    throw new Error(await response.text());
  }
  const data = await response.json();
  return data.displays;
}

export async function getScreenSize(
  deviceId: string,
  displayId: string,
): Promise<{ width: number; height: number }> {
  const response = await fetch(
    `/api/devices/${deviceId}/screen-size?display_id=${encodeURIComponent(displayId)}`,
  );
  if (!response.ok) {
    throw new Error(await response.text());
  }
  return response.json();
}

export async function postTap(
  deviceId: string,
  payload: { x: number; y: number; display_id: string },
): Promise<void> {
  const response = await fetch(`/api/devices/${deviceId}/tap`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
  });
  if (!response.ok) {
    throw new Error(await response.text());
  }
}
