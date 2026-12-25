import { asset } from "./asset";

/** Nothing of the film is fetched until someone presses play. */
export default function Film() {
  return (
    <figure id="tour" className="film">
      <video
        src={asset("/media/tour.mp4")}
        poster={asset("/media/poster.jpg")}
        controls
        muted
        playsInline
        preload="none"
        width={1920}
        height={1080}
        aria-label="12 second animation of claims moving from bronze to silver to gold"
      />
      <figcaption>A 12 second tour, drawn from the pipeline&apos;s own output. No sound. I made it before I added the last 3 Python tests.</figcaption>
    </figure>
  );
}
