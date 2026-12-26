import React, { useMemo } from "react";

const COLORS = ["#ffc21a", "#ffffff", "#ff7fac", "#1f0a18", "#2aa7b8"];

export default function Confetti({ burstKey }) {
  const pieces = useMemo(
    () =>
      Array.from({ length: 28 }, (_, i) => ({
        id: `${burstKey}-${i}`,
        left: `${Math.random() * 100}%`,
        delay: `${Math.random() * 0.35}s`,
        duration: `${1.4 + Math.random() * 0.9}s`,
        color: COLORS[i % COLORS.length],
        rotate: `${Math.random() * 360}deg`,
        size: `${8 + Math.random() * 8}px`,
      })),
    [burstKey]
  );

  if (!burstKey) return null;

  return (
    <div className="confetti-layer" aria-hidden="true">
      {pieces.map((p) => (
        <span
          key={p.id}
          className="confetti-piece"
          style={{
            left: p.left,
            background: p.color,
            width: p.size,
            height: `calc(${p.size} / 2)`,
            animationDelay: p.delay,
            animationDuration: p.duration,
            transform: `rotate(${p.rotate})`,
          }}
        />
      ))}
    </div>
  );
}
