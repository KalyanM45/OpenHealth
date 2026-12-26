/** A medicine pack in outline. What is printed on the front goes inside. */
export function PackSides() {
  return (
    <>
      <span className="pack-top" aria-hidden="true" />
      <span className="pack-side" aria-hidden="true" />
      <span className="blister" aria-hidden="true">
        {Array.from({ length: 10 }, (_, i) => (
          <i key={i} />
        ))}
      </span>
    </>
  );
}
