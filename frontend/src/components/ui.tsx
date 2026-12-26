import type { ReactNode } from "react";

export function Notice({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="notice" role="alert">
      <h1>{title}</h1>
      {children}
    </div>
  );
}

export function Loading({ children = "Loading" }: { children?: ReactNode }) {
  return (
    <p className="loading" role="status">
      {children}
    </p>
  );
}

/** A label that changes with a state. Both words lie in one cell, so the button keeps its width and nothing beside it moves. */
export function Swap({ on, children }: { on: boolean; children: [off: string, on: string] }) {
  return (
    <span className="swap">
      {children.map((word, i) => (
        <span key={word} hidden={on !== (i === 1)}>
          {word}
        </span>
      ))}
    </span>
  );
}

export function List({ items, ordered }: { items: string[]; ordered?: boolean }) {
  const Tag = ordered ? "ol" : "ul";
  return (
    <Tag>
      {items.map((item) => (
        <li key={item}>{item}</li>
      ))}
    </Tag>
  );
}
