import { useEffect, useRef, useState } from "react";
import type { AnatomyScene, View as SceneView } from "./scene";

export interface View extends SceneView {
  /** The page has no use for the body. */
  hidden?: boolean;
}

/** Night: points of light gather. Dawn: the scan line runs down and the app appears behind it. Then day. */
export type Act = "night" | "dawn" | "day";

interface Props {
  view: View;
  page: string;
  /** How far the opening is. */
  act: Act;
  onGathered: () => void;
  onLine: (y: number) => void;
  /** An organ to light up without moving. */
  lit?: string;
  /** Called with the organ that was clicked, or with nothing when the click missed. */
  onPick?: (organ?: string) => void;
  /** What to say about an organ under its name. */
  caption?: (organ: string) => string;
}

/**
 * The body behind every page. Where it stands on the page is set in CSS (--x, --y, --w, --h on .body), so layouts
 * can change without touching the 3D code. Everything it shows is also in the text, so screen readers skip it.
 */
export function Body({ view, page, act, onGathered, onLine, lit, onPick, caption }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const canvas = useRef<HTMLCanvasElement>(null);
  const tip = useRef<HTMLDivElement>(null);
  const [scene, setScene] = useState<AnatomyScene>();
  const [ready, setReady] = useState(false);
  const [pointed, setPointed] = useState<string>();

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
          made.onHover = (organ, x, y) => {
            setPointed(organ);
            if (tip.current) tip.current.style.transform = `translate(${x + 18}px, ${y - 12}px)`;
          };
          made.resize(box.current!.clientWidth, box.current!.clientHeight);
          setScene(made);
        })
        .catch(() => onGathered()); // no WebGL: the pages work without the picture
    });
    observer.observe(box.current!);
    return () => {
      live = false;
      observer.disconnect();
      made?.dispose();
    };
    // The scene is made once; `onGathered` never changes.
  }, [onGathered]);

  useEffect(() => {
    if (scene) scene.onPick = onPick;
  }, [scene, onPick]);

  useEffect(() => {
    if (scene) Object.assign(scene, { onGathered, onLine });
  }, [scene, onGathered, onLine]);

  useEffect(() => scene?.light(lit), [scene, lit]);

  useEffect(() => {
    if (act !== "night") scene?.reveal();
  }, [scene, act]);

  const { organ, height, follow, hidden } = view;
  const opening = useRef(false);
  opening.current = page === "home" && act === "night";
  useEffect(() => {
    if (hidden) return scene?.sleep();
    scene?.show({ organ, height, follow, intro: opening.current }).then(
      () => setReady(true),
      () => undefined,
    );
  }, [scene, page, organ, height, follow, hidden]);

  const said = pointed && caption?.(pointed);
  return (
    <div ref={box} className={`body${ready ? " ready" : ""}${organ ? "" : " resting"}${hidden ? " gone" : ""}`} aria-hidden="true">
      <canvas ref={canvas} />
      <div ref={tip} className="tip" hidden={!pointed || !onPick}>
        <strong>{pointed}</strong>
        {said && <span>{said}</span>}
      </div>
    </div>
  );
}
