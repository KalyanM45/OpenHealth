"""Links per-frame detections into tracks, so one lesion is one finding rather than thirty boxes.

Matching is two-stage, after ByteTrack: confident boxes match first, then weaker boxes may extend a track
that already exists but can never start one. That keeps faint first and last slices of a real lesion while
dropping isolated faint boxes.
"""

from dataclasses import dataclass, field

import numpy as np


@dataclass(frozen=True)
class Detection:
    frame: int
    box: tuple[float, float, float, float]  # x1, y1, x2, y2 as fractions of the frame
    score: float
    kinds: tuple[float, ...] = ()  # strength per class, for models that tell kinds of finding apart


@dataclass
class Track:
    id: int
    detections: list[Detection] = field(default_factory=list)

    @property
    def last(self) -> Detection:
        return self.detections[-1]

    @property
    def score(self) -> float:
        """Mean of the three strongest frames: one lucky frame cannot carry a track."""
        return float(np.mean(sorted((d.score for d in self.detections), reverse=True)[:3]))


def iou(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    w = min(a[2], b[2]) - max(a[0], b[0])
    h = min(a[3], b[3]) - max(a[1], b[1])
    if w <= 0 or h <= 0:
        return 0.0
    inter = w * h
    return inter / ((a[2] - a[0]) * (a[3] - a[1]) + (b[2] - b[0]) * (b[3] - b[1]) - inter)


def _match(tracks: list[Track], detections: list[Detection], min_iou: float) -> tuple[list[Track], list[Detection]]:
    """Greedy best-overlap matching. Extends tracks in place; returns what is left unmatched."""
    pairs = sorted(
        ((iou(t.last.box, d.box), i, j) for i, t in enumerate(tracks) for j, d in enumerate(detections)),
        reverse=True,
    )
    used_t: set[int] = set()
    used_d: set[int] = set()
    for overlap, i, j in pairs:
        if overlap < min_iou:
            break
        if i not in used_t and j not in used_d:
            tracks[i].detections.append(detections[j])
            used_t.add(i)
            used_d.add(j)
    return (
        [t for i, t in enumerate(tracks) if i not in used_t],
        [d for j, d in enumerate(detections) if j not in used_d],
    )


def track(
    frames: list[list[Detection]],
    *,
    start_score: float,
    keep_score: float,
    min_iou: float = 0.15,
    max_gap: int = 2,
    min_length: int = 2,
) -> list[Track]:
    live: list[Track] = []
    finished: list[Track] = []
    next_id = 1
    for index, detections in enumerate(frames):
        finished += [t for t in live if index - t.last.frame > max_gap + 1]
        live = [t for t in live if index - t.last.frame <= max_gap + 1]
        strong = [d for d in detections if d.score >= start_score]
        weak = [d for d in detections if keep_score <= d.score < start_score]
        waiting, unmatched = _match(live, strong, min_iou)
        _match(waiting, weak, min_iou)
        for d in unmatched:
            live.append(Track(next_id, [d]))
            next_id += 1
    kept = [t for t in finished + live if len(t.detections) >= min(min_length, len(frames))]
    kept.sort(key=lambda t: t.score, reverse=True)
    for number, t in enumerate(kept, start=1):
        t.id = number
    return kept
