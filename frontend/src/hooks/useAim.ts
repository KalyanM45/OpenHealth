import { useCallback, useEffect, useRef, useState } from "react";

/** Long enough that a mouse on its way elsewhere moves nothing, short enough to feel immediate. */
const ARRIVE = 80;
/** Longer, so that the gap between two rows does not send the body back. */
const LEAVE = 260;

/** The organ that is being pointed at in a list, for moving the body to it. */
export function useAim(): [organ: string | undefined, aim: (organ?: string) => void] {
  const [organ, setOrgan] = useState<string>();
  const timer = useRef<ReturnType<typeof setTimeout>>();
  const aim = useCallback((next?: string) => {
    clearTimeout(timer.current);
    timer.current = setTimeout(() => setOrgan(next), next ? ARRIVE : LEAVE);
  }, []);
  useEffect(() => () => clearTimeout(timer.current), []);
  return [organ, aim];
}
