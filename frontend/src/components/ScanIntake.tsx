import { useEffect, useRef, useState } from "react";
import type { Condition } from "../api/types";
import { needs } from "../conditions";
import { Tile, type Shot } from "./Films";

const RECORDING = ".csv,.txt,.tsv,.dat";
const ACCEPT = ".mp4,.mov,.avi,.webm,.mkv,.m4v,.zip,.tif,.tiff,.png,.jpg,.jpeg,.bmp,.webp,.gif";

interface Props {
  condition: Condition;
  /** The example being pointed at, shown faintly on the screen. */
  peek?: Shot;
  onFiles: (files: File[]) => void;
}

/** Nothing can be dragged on a phone. */
const TOUCH = window.matchMedia?.("(hover: none)").matches ?? false;

/** The empty screen, waiting for a scan. The whole window accepts a drop or a paste. */
export function ScanIntake({ condition, peek, onFiles }: Props) {
  const input = useRef<HTMLInputElement>(null);
  const [over, setOver] = useState(false);
  const send = useRef(onFiles);
  send.current = onFiles;

  useEffect(() => {
    const drag = (e: DragEvent) => {
      e.preventDefault();
      setOver(e.type === "dragover");
      if (e.type === "drop" && e.dataTransfer?.files.length) send.current([...e.dataTransfer.files]);
    };
    const leave = (e: DragEvent) => !e.relatedTarget && setOver(false);
    const paste = (e: ClipboardEvent) => e.clipboardData?.files.length && send.current([...e.clipboardData.files]);
    window.addEventListener("dragover", drag);
    window.addEventListener("drop", drag);
    window.addEventListener("dragleave", leave);
    window.addEventListener("paste", paste);
    return () => {
      window.removeEventListener("dragover", drag);
      window.removeEventListener("drop", drag);
      window.removeEventListener("dragleave", leave);
      window.removeEventListener("paste", paste);
    };
  }, []);

  const recording = condition.modality === "signal";
  const what = needs(condition).toLowerCase().replace("ecg", "ECG").replace("eeg", "EEG").replace("mri", "MRI").replace("x-ray", "X-ray");
  return (
    <div className={`stage intake${over ? " over" : ""}${peek ? " peeking" : ""}`}>
      {peek && (
        <div className="stage-film">
          <Tile {...peek} />
        </div>
      )}
      <button type="button" className="drop" onClick={() => input.current?.click()} title={condition.image_hint ?? undefined}>
        <span className="drop-word">{over ? "Let go" : `${TOUCH ? "Add" : "Drop"} ${/^[aeiou]/i.test(what) ? "an" : /^MRI|^X|^E[CE]G/.test(what) ? "an" : "a"} ${what}${TOUCH ? "" : " here"}`}</span>
        <span className="button">Choose a file</span>
        <small>{condition.unit === "image" ? "PNG, JPG or TIFF" : recording ? "CSV or TXT, 10 seconds to 2 minutes" : "Video, ZIP, TIFF or pictures"}</small>
      </button>
      <input
        ref={input}
        type="file"
        accept={recording ? RECORDING : ACCEPT}
        multiple={condition.unit !== "image" && !recording}
        hidden
        data-testid="scan-files"
        onChange={(e) => e.target.files?.length && onFiles([...e.target.files])}
      />
    </div>
  );
}
