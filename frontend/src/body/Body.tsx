import { useEffect, useRef, useState } from "react";
import type { AnatomyScene, View } from "./scene";

export type { View } from "./scene";

/**
 * The body behind every page. Where it stands on the page is set in CSS (--x, --y, --w, --h on .body), so layouts
 * can change without touching the 3D code. Everything it shows is also in the text, so screen readers skip it.
 */
export function Body({ view, page, onPick }: { view: View; page: string; onPick: (part: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const [scene, setScene] = useState<AnatomyScene>();
  const [ready, setReady] = useState(false);

  useEffect(() => {
    let live = true;
    let made: AnatomyScene | undefined;
    let asked = false;
    const observer = new ResizeObserver(([e]) => {
      const { width, height } = e.contentRect;
      made?.resize(width, height);
      // Phones hide the body on most pages, and then never download it.
      if (asked || !width) return;
      asked = true;
      // The 3D code is a separate download, so text and controls never wait for it.
      import("./scene")
        .then(({ AnatomyScene }) => {
          if (!live) return;
          made = new AnatomyScene(canvas.current!, box.current!);
          made.onPick = onPick;
          made.resize(box.current!.clientWidth, box.current!.clientHeight);
          setScene(made);
        })
        .catch(() => undefined); // no WebGL: the pages work without the picture
    });
    observer.observe(box.current!);
    return () => {
      live = false;
      observer.disconnect();
      made?.dispose();
    };
  }, [onPick]);

  const { organ, height, follow } = view;
  useEffect(() => {
    scene?.show({ organ, height, follow }).then(
      () => setReady(true),
      () => undefined,
    );
  }, [scene, page, organ, height, follow]);

  return (
    <div ref={box} className={`body${ready ? " ready" : ""}`} aria-hidden="true">
      <canvas ref={canvas} />
    </div>
  );
}
