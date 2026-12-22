"use client";

import { useEffect, useRef, useState } from "react";
import * as THREE from "three";
import { RoomEnvironment } from "three/examples/jsm/environments/RoomEnvironment.js";

const METALS = [
  { name: "Bronze", color: 0xb7784a },
  { name: "Silver", color: 0xd4d8de },
  { name: "Gold", color: 0xd8ac52 },
];

/** Three metal medallions, one per data layer. Loaded lazily; still when reduced motion is on. */
export default function Medallions() {
  const host = useRef<HTMLDivElement>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    let renderer: THREE.WebGLRenderer;
    try {
      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
    } catch {
      setFailed(true);
      return;
    }
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    el.appendChild(renderer.domElement);

    const scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(renderer);
    scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;

    const camera = new THREE.PerspectiveCamera(30, 1, 0.1, 100);
    camera.position.set(0, 0, 11);

    const coins = METALS.map((m, i) => {
      const group = new THREE.Group();
      const mat = new THREE.MeshStandardMaterial({ color: m.color, metalness: 1, roughness: 0.28 });
      const body = new THREE.Mesh(new THREE.CylinderGeometry(1, 1, 0.16, 96), mat);
      body.rotation.x = Math.PI / 2;
      const rim = new THREE.Mesh(new THREE.TorusGeometry(0.9, 0.045, 24, 128), mat);
      rim.position.z = 0.09;
      const rimBack = rim.clone();
      rimBack.position.z = -0.09;
      group.add(body, rim, rimBack);
      group.position.x = (i - 1) * 2.55;
      scene.add(group);
      return group;
    });

    const resize = () => {
      const w = el.clientWidth;
      const h = el.clientHeight;
      renderer.setSize(w, h, false);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
    };
    resize();
    const ro = new ResizeObserver(resize);
    ro.observe(el);

    let frame = 0;
    const start = performance.now();
    const tick = () => {
      const t = (performance.now() - start) / 1000;
      coins.forEach((c, i) => {
        c.rotation.y = still ? 0.35 : Math.sin(t * 0.55 + i * 0.9) * 0.55 + 0.2;
        c.position.y = still ? 0 : Math.sin(t * 0.8 + i * 1.3) * 0.06;
      });
      renderer.render(scene, camera);
      if (!still) frame = requestAnimationFrame(tick);
    };
    tick();

    return () => {
      cancelAnimationFrame(frame);
      ro.disconnect();
      renderer.dispose();
      pmrem.dispose();
      el.removeChild(renderer.domElement);
    };
  }, []);

  if (failed) return <FlatMedallions />;

  return (
    <div
      ref={host}
      role="img"
      aria-label="Bronze, silver and gold medallions, one for each data layer"
      className="h-full w-full [&>canvas]:h-full [&>canvas]:w-full"
    />
  );
}

/** Static fallback when WebGL is not available. */
export function FlatMedallions() {
  const fills = ["#b7784a", "#c9ced6", "#d1a24a"];
  return (
    <svg viewBox="0 0 700 260" role="img" aria-label="Bronze, silver and gold medallions, one for each data layer" className="h-full w-full">
      {fills.map((f, i) => (
        <g key={f} transform={`translate(${130 + i * 220} 130)`}>
          <circle r="96" fill={f} />
          <circle r="82" fill="none" stroke="#1c1814" strokeOpacity="0.18" strokeWidth="3" />
        </g>
      ))}
    </svg>
  );
}
