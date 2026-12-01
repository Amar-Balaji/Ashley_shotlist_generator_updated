"use client";

import { useEffect, useRef, useState } from "react";
import {
  getHelperFile,
  getHelperStatus,
  helperOnline,
  startHelperExport,
  HelperJob,
} from "../../lib/pimHelperApi";
import WizardLoading from "./WizardLoading";

const POLL_MS = 1500;
const SERIES_RE = /^[A-Z0-9][A-Z0-9\-_]{1,30}$/;

/**
 * Step 1 option: export the PIM sheet from inRiver through the helper running
 * on this PC, then drop the file straight into the wizard (same path as a
 * dragged-in upload).
 */
export default function LocalPimFetch({ onFile }: { onFile: (file: File) => void }) {
  const [open, setOpen] = useState(false);
  const [online, setOnline] = useState<boolean | null>(null);
  const [series, setSeries] = useState("");
  const [job, setJob] = useState<HelperJob | null>(null);
  const [error, setError] = useState("");
  const onFileRef = useRef(onFile);
  onFileRef.current = onFile;

  const check = async () => {
    setOnline(null);
    setOnline(await helperOnline());
  };

  useEffect(() => {
    if (open) check();
  }, [open]);

  // Poll while the export runs; when it's done, load the file into Step 1.
  useEffect(() => {
    if (job?.state !== "running") return;
    let cancelled = false;
    const timer = setInterval(async () => {
      try {
        const next = await getHelperStatus();
        if (cancelled) return;
        setJob(next);
        if (next.state === "error") setError(next.error || "The export failed.");
        // "done" is handled by the effect below. Loading the file here would be
        // cancelled: setJob(next) re-runs this effect and its cleanup.
        if (next.state !== "running") clearInterval(timer);
      } catch (err) {
        if (cancelled) return;
        clearInterval(timer);
        setOnline(false);
        setJob(null);
        setError(err instanceof Error ? err.message : "Lost the PIM helper.");
      }
    }, POLL_MS);
    return () => {
      cancelled = true;
      clearInterval(timer);
    };
  }, [job?.state]);

  // Export finished: pull the file from the helper and hand it to Step 1.
  // Keyed on the job id so each export is loaded exactly once.
  const loadedJobRef = useRef<number | null>(null);
  useEffect(() => {
    if (job?.state !== "done" || loadedJobRef.current === job.id) return;
    loadedJobRef.current = job.id;
    const series = job.series;
    (async () => {
      try {
        const file = await getHelperFile(series);
        onFileRef.current(file);
      } catch (err) {
        setJob(null);
        setError(err instanceof Error ? err.message : "Couldn't load the export.");
      }
    })();
  }, [job?.state, job?.id, job?.series]);

  const run = async (e: React.FormEvent) => {
    e.preventDefault();
    const s = series.trim().toUpperCase();
    if (!SERIES_RE.test(s)) {
      setError("Enter a valid Series # (e.g. B1010).");
      return;
    }
    setError("");
    try {
      setJob(await startHelperExport(s));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Couldn't reach the PIM helper.");
      setOnline(await helperOnline());
    }
  };

  const reset = () => {
    setJob(null);
    setError("");
  };

  if (!open) {
    return (
      <div className="inriver-fetch">
        <button type="button" className="inriver-toggle" onClick={() => setOpen(true)}>
          Or export it from inRiver with the PIM helper
        </button>
      </div>
    );
  }

  const running = job?.state === "running";

  return (
    <div className="inriver-fetch pim-helper">
      <p className="pim-helper-status">
        PIM helper:{" "}
        {online === null ? (
          <span className="pim-helper-dot checking">checking…</span>
        ) : online ? (
          <span className="pim-helper-dot ok">connected</span>
        ) : (
          <span className="pim-helper-dot off">
            not running
            <button type="button" className="inriver-toggle pim-helper-retry" onClick={check}>
              Retry
            </button>
          </span>
        )}
      </p>

      {online === false && (
        <p className="inriver-note">
          Double-click <strong>start_pim_helper.bat</strong> on this PC, keep the window open,
          then select Retry.
        </p>
      )}

      {running ? (
        <>
          <WizardLoading tagline={`${job?.series}: ${job?.step || "Starting"}…`} />
          <p className="inriver-note">
            Edge opens on this PC — sign in to inRiver if it asks. The sheet loads here
            automatically when it&apos;s done.
          </p>
        </>
      ) : job?.state === "done" ? (
        <WizardLoading tagline="Loading the export…" />
      ) : (
        <form className="pim-helper-form" onSubmit={run}>
          <input
            className="inriver-input"
            placeholder="Series # e.g. B1010"
            value={series}
            onChange={(e: React.ChangeEvent<HTMLInputElement>) => setSeries(e.target.value.toUpperCase())}
            aria-label="Series number"
            autoComplete="off"
          />
          <button type="submit" className="btn-ashley-primary" disabled={!online || !series.trim()}>
            Export
          </button>
        </form>
      )}

      {error && (
        <>
          <p className="inriver-error">{error}</p>
          {job?.state === "error" && (
            <button type="button" className="inriver-toggle" onClick={reset}>
              Try again
            </button>
          )}
        </>
      )}
    </div>
  );
}
