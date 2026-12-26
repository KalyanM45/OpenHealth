import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import type { Condition } from "../api/types";
import { Examples, type Shot } from "./Films";

interface Props {
  condition: Condition;
  /** The example on the screen. */
  current?: string;
  busy?: boolean;
  onSample: (sample: string, shot: Shot) => void;
  onPeek?: (shot?: Shot) => void;
  children: ReactNode;
}

/** One dark screen that stays in place from the upload through the reading to the result, with the examples in a line above it. */
export function Stage({ condition, current, busy, onSample, onPeek, children }: Props) {
  return (
    <>
      <div className="stage-top no-print">
        <Link to={`/check/${condition.id}`}>{condition.name}</Link>
        {condition.samples.length > 0 && (
          <Examples condition={condition} current={current} busy={busy} onPick={onSample} onPeek={onPeek} />
        )}
      </div>
      {children}
    </>
  );
}
