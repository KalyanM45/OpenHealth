import { useEffect, useRef, useState } from "react";
import type { Condition } from "../api/types";

const ACCEPT = ".mp4,.mov,.avi,.webm,.mkv,.m4v,.zip,.tif,.tiff,.png,.jpg,.jpeg,.bmp,.webp,.gif";

interface Props {
  condition: Condition;
  busy: boolean;
  onFiles: (files: File[]) => void;
  onSample: (sample: string) => void;
}

/** The whole window accepts the drop; the black film shows where it will land. */
export function ScanIntake({ condition, busy, onFiles, onSample }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const send = useRef(onFiles);
  send.current = onFiles;

  useEffect(() => {
    const drag = (e: DragEvent) => {
      e.preventDefault();
      setOver(e.type === "dragover");
      if (e.type === "drop" && e.dataTransfer?.files.length && !busy) send.current([...e.dataTransfer.files]);
    };
    const leave = (e: DragEvent) => !e.relatedTarget && setOver(false);
    window.addEventListener("dragover", drag);
    window.addEventListener("drop", drag);
    window.addEventListener("dragleave", leave);
    return () => {
      window.removeEventListener("dragover", drag);
      window.removeEventListener("drop", drag);
      window.removeEventListener("dragleave", leave);
    };
  }, [busy]);

  return (
    <>
      <button type="button" className={`film-intake${over ? " over" : ""}`} onClick={() => input.current?.click()} disabled={busy}>
        <strong>{busy ? "Reading the scan" : over ? "Let go to start" : "Drop a scan here, or choose files"}</strong>
        {!busy && <span>{condition.image_hint}</span>}
      </button>
      <input
        ref={input}
        type="file"
        accept={ACCEPT}
        multiple
        hidden
        data-testid="scan-files"
        onChange={(e) => e.target.files?.length && onFiles([...e.target.files])}
      />
      {condition.samples.length > 0 && (
        <p className="samples">
          Or try:
          {condition.samples.map((s) => (
            <button key={s} type="button" className="link" onClick={() => onSample(s)} disabled={busy}>
              {s.replace("-", " ")}
            </button>
          ))}
        </p>
      )}
    </>
  );
}
