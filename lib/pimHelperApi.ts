// Talks to the PIM Export helper running on the user's own PC
// (local_helper/start_pim_helper.bat -> http://localhost:8765).
// The deployed Vercel site calls it straight from the browser; nothing goes
// through Vercel's servers. Override with NEXT_PUBLIC_PIM_HELPER_URL if needed.
export const PIM_HELPER_URL = process.env.NEXT_PUBLIC_PIM_HELPER_URL ?? "http://localhost:8765";

export type HelperState = "idle" | "running" | "done" | "error";

export interface HelperJob {
  id: number;
  series: string;
  state: HelperState;
  step: string;
  file: string;
  error: string;
}

async function errorOf(res: Response, fallback: string): Promise<string> {
  const body = await res.json().catch(() => null);
  return body?.error || `${fallback}: ${res.status}`;
}

/** True when the helper window is open on this PC. */
export async function helperOnline(): Promise<boolean> {
  try {
    const res = await fetch(`${PIM_HELPER_URL}/health`, { cache: "no-store" });
    return res.ok;
  } catch {
    return false;
  }
}

/** Starts the inRiver export for one series. */
export async function startHelperExport(series: string): Promise<HelperJob> {
  const res = await fetch(`${PIM_HELPER_URL}/run`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ series }),
  });
  if (!res.ok) throw new Error(await errorOf(res, "Couldn't start the export"));
  return res.json();
}

export async function getHelperStatus(): Promise<HelperJob> {
  const res = await fetch(`${PIM_HELPER_URL}/status`, { cache: "no-store" });
  if (!res.ok) throw new Error(await errorOf(res, "Lost the helper"));
  return res.json();
}

/**
 * Pulls the finished export as a File, shaped exactly like a dragged-in
 * upload so it goes through the normal Step 1 detect flow.
 */
export async function getHelperFile(series: string): Promise<File> {
  const res = await fetch(`${PIM_HELPER_URL}/file`, { cache: "no-store" });
  if (!res.ok) throw new Error(await errorOf(res, "Couldn't load the export"));
  const blob = await res.blob();
  return new File([blob], `${series.trim().toUpperCase()}_PIM.xlsx`, {
    type: blob.type || "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  });
}
