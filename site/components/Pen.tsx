/** A hand drawn line. It is decoration only: the words beside it carry the meaning. */
export default function Pen({ kind }: { kind: "strike" | "underline" }) {
  return (
    <svg className={`pen pen-${kind}`} viewBox="0 0 100 20" preserveAspectRatio="none" aria-hidden="true">
      <path
        d={kind === "strike" ? "M1 14 C 18 11, 30 12.5, 50 9.5 S 80 8, 99 4" : "M1 11 C 22 7, 40 8, 58 9.5 S 88 9, 99 6"}
        fill="none"
        vectorEffect="non-scaling-stroke"
      />
    </svg>
  );
}
