"use client";

import { useEffect, useRef } from "react";
import page, { count } from "./figures";

const HOLD = 2.6;

type Scene = ReturnType<typeof import("./dots/scene").createScene>;

/**
 * Six payment records, drawn live, so the movement follows the screen's own rate and stays sharp at
 * any size. It loads when it is nearly in view, loops while it is in view, and holds on the right total
 * before it starts over. The bar below shows how far along it is. People who ask for less motion get a
 * still summary.
 */
export default function Dots() {
  const stage = useRef<HTMLDivElement>(null);
  const bar = useRef<HTMLSpanElement>(null);

  useEffect(() => {
    const box = stage.current!;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)");
    let scene: Scene | null = null;
    let end = 0;
    let t = 0;
    let last = 0;
    let frame = 0;
    let gone = false;
    let started = false;
    let resumeInView = false;

    const tick = (now: number) => {
      t += Math.min(0.1, (now - last) / 1000);
      if (t >= end + HOLD) t = 0;
      last = now;
      if (bar.current) bar.current.style.transform = `scaleX(${(t / (end + HOLD)).toFixed(4)})`;
      scene!.render(Math.min(t, end));
      frame = requestAnimationFrame(tick);
    };
    const pause = () => {
      cancelAnimationFrame(frame);
      frame = 0;
      box.dataset.state = "paused";
    };
    const play = () => {
      if (!scene || frame) return;
      started = true;
      last = performance.now();
      frame = requestAnimationFrame(tick);
      box.dataset.state = "playing";
    };

    const load = async () => {
      const [module] = await Promise.all([import("./dots/scene"), document.fonts.ready]);
      if (gone) return;
      scene = module.createScene(box);
      end = module.DURATION;
      scene.lay("tall", still.matches);
      scene.render(0);
      box.dataset.ready = "";
      seen.observe(box);
    };
    const near = new IntersectionObserver(
      ([e]) => {
        if (!e.isIntersecting) return;
        near.disconnect();
        load();
      },
      { rootMargin: "500px" },
    );
    const seen = new IntersectionObserver(
      ([e]) => {
        if (e.isIntersecting && ((!started && !still.matches) || resumeInView)) {
          resumeInView = false;
          play();
        } else if (!e.isIntersecting && frame) {
          resumeInView = true;
          pause();
        }
      },
      { threshold: 0.4 },
    );
    near.observe(box);
    // The tests use this to look at exact moments, and to make the picture for link previews.
    const seek = (e: Event) => {
      const detail = (e as CustomEvent<{ t: number; layout?: "wide" | "tall"; summary?: boolean }>).detail;
      cancelAnimationFrame(frame);
      frame = 0;
      started = true;
      t = detail.t;
      if (detail.layout) scene?.lay(detail.layout, detail.summary);
      scene?.render(t);
    };
    box.addEventListener("dots:seek", seek);

    return () => {
      gone = true;
      cancelAnimationFrame(frame);
      near.disconnect();
      seen.disconnect();
      box.removeEventListener("dots:seek", seek);
      scene?.stop();
    };
  }, []);

  return (
    <section id="dots" className="dots" aria-labelledby="dots-title">
      <h2 id="dots-title">How a wrong total becomes the right one.</h2>
      <figure>
        <div
          ref={stage}
          className="dots-stage"
          role="img"
          aria-label="Animation of six payment records. Added up as they arrive they give $377.34. One was sent twice, so the copy comes out and the total is $205.56. One was paid and then taken back, so the two cancel out and the total stays the same. One patient had no coverage that day, so the payment waits for review. The correct total is $165.29."
        />
        <div className="loop dots-loop" aria-hidden="true">
          <span ref={bar} />
        </div>
        <div className="dots-bar">
          <figcaption>
            Six records from my synthetic file. The same checks run on all {count(page.records)}. No sound.
          </figcaption>
        </div>
      </figure>
    </section>
  );
}
