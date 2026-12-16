"use client";

import { useEffect, useRef } from "react";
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

  useEffect(() => {
    const el = host.current;
    if (!el) return;
    const still = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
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

  return (
    <div
      ref={host}
      role="img"
      aria-label="Bronze, silver and gold medallions, one for each data layer"
      className="h-full w-full [&>canvas]:h-full [&>canvas]:w-full"
    />
  );
}
