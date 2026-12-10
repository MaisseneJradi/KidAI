import { motion, useReducedMotion } from "framer-motion";
import type { ReactNode } from "react";
import type { ArtId } from "../lib/art";

/**
 * Petits dessins animés de KidAI (créations originales), à la place des photos :
 * un fond de couleur douce et un objet dessiné avec un gros contour, comme une bande dessinée.
 */

const INK = "#2B2D42";
const line = { stroke: INK, strokeWidth: 6, strokeLinejoin: "round" as const };

const BG: Record<ArtId, string> = {
  sciences: "#CDEFE0",
  espace: "#DCD3F5",
  animaux: "#FFE9B8",
  histoire: "#FFD9C2",
  corps: "#FFD6DF",
  livres: "#CFE6FA",
  ciel: "#BDE3FA",
  volcan: "#FFE2C4",
  etoile: "#FADCEB",
};

function Float({ children, d = 3, y = 8 }: { children: ReactNode; d?: number; y?: number }) {
  const reduce = useReducedMotion();
  return (
    <motion.g
      animate={reduce ? undefined : { y: [0, -y, 0] }}
      transition={{ duration: d, repeat: Infinity, ease: "easeInOut" }}
    >
      {children}
    </motion.g>
  );
}

function Face({ x, y, s = 1 }: { x: number; y: number; s?: number }) {
  return (
    <g transform={`translate(${x} ${y}) scale(${s})`}>
      <circle cx="-12" cy="0" r="5" fill={INK} />
      <circle cx="12" cy="0" r="5" fill={INK} />
      <path d="M-9 12 q9 9 18 0" fill="none" stroke={INK} strokeWidth="4" strokeLinecap="round" />
      <circle cx="-22" cy="10" r="5" fill="#FF8FA3" opacity="0.7" />
      <circle cx="22" cy="10" r="5" fill="#FF8FA3" opacity="0.7" />
    </g>
  );
}

function Heart() {
  const reduce = useReducedMotion();
  return (
    <motion.g
      style={{ transformBox: "fill-box", transformOrigin: "50% 50%" }}
      animate={reduce ? undefined : { scale: [1, 1.08, 1, 1.05, 1] }}
      transition={{ duration: 1.4, repeat: Infinity }}
    >
      <path
        d="M200 250 C80 170 90 70 150 70 C180 70 195 90 200 105 C205 90 220 70 250 70 C310 70 320 170 200 250z"
        fill="#E0505F"
        {...line}
      />
      <Face x={200} y={150} />
    </motion.g>
  );
}

const SCENES: Record<ArtId, () => ReactNode> = {
  sciences: () => (
    <>
      <Float d={2.4} y={14}>
        <circle cx="230" cy="70" r="12" fill="#FFFFFF" {...line} strokeWidth={4} />
        <circle cx="190" cy="45" r="8" fill="#FFFFFF" {...line} strokeWidth={4} />
      </Float>
      <path
        d="M175 90 h50 v50 l45 90 q5 20 -15 20 h-110 q-20 0 -15 -20 l45 -90z"
        fill="#FFFFFF"
        {...line}
      />
      <path d="M160 190 h80 l22 44 q4 16 -12 16 h-100 q-16 0 -12 -16z" fill="#6FD3A8" />
      <path
        d="M175 90 h50 v50 l45 90 q5 20 -15 20 h-110 q-20 0 -15 -20 l45 -90z"
        fill="none"
        {...line}
      />
      <rect x="168" y="80" width="64" height="16" rx="8" fill="#F2B84B" {...line} />
      <Face x={200} y={215} s={0.8} />
    </>
  ),
  espace: () => (
    <>
      <circle cx="310" cy="80" r="34" fill="#F6B8AE" {...line} />
      <ellipse cx="310" cy="80" rx="60" ry="14" fill="none" {...line} />
      <Float d={2}>
        <path d="M200 40 q50 50 30 150 h-60 q-20 -100 30 -150z" fill="#FFFFFF" {...line} />
        <circle cx="200" cy="105" r="20" fill="#8FD3F4" {...line} />
        <path d="M170 160 l-35 40 l35 -5z M230 160 l35 40 l-35 -5z" fill="#E0707F" {...line} />
        <path d="M180 192 q20 60 40 0z" fill="#FFC94D" {...line} />
      </Float>
    </>
  ),
  animaux: () => (
    <>
      <path d="M120 120 l20 -80 l60 50z M280 120 l-20 -80 l-60 50z" fill="#F28C38" {...line} />
      <path
        d="M200 70 q100 0 100 90 q0 70 -100 100 q-100 -30 -100 -100 q0 -90 100 -90z"
        fill="#F28C38"
        {...line}
      />
      <path
        d="M200 260 q-70 -20 -85 -80 q50 20 85 20 q35 0 85 -20 q-15 60 -85 80z"
        fill="#FFFFFF"
        {...line}
      />
      <circle cx="170" cy="150" r="8" fill={INK} />
      <circle cx="230" cy="150" r="8" fill={INK} />
      <ellipse cx="200" cy="195" rx="14" ry="10" fill={INK} />
    </>
  ),
  histoire: () => (
    <>
      <path d="M0 260 q200 -40 400 0 v40 h-400z" fill="#9CCB6E" {...line} />
      <path d="M100 110 l100 -55 l100 55z" fill="#FFF1D6" {...line} />
      <rect x="95" y="110" width="210" height="18" fill="#FFF1D6" {...line} />
      {[120, 180, 240].map((x) => (
        <rect key={x} x={x} y="128" width="34" height="110" fill="#FFF1D6" {...line} />
      ))}
      <rect x="85" y="236" width="230" height="20" rx="4" fill="#FFF1D6" {...line} />
    </>
  ),
  corps: () => <Heart />,
  livres: () => (
    <>
      <rect x="110" y="200" width="180" height="40" rx="8" fill="#4FA88A" {...line} />
      <rect x="125" y="160" width="160" height="40" rx="8" fill="#F2B84B" {...line} />
      <rect x="115" y="120" width="170" height="40" rx="8" fill="#E0707F" {...line} />
      <Float d={2.8} y={10}>
        <path
          d="M200 100 q-40 -30 -90 -20 v-50 q50 -10 90 20 q40 -30 90 -20 v50 q-50 -10 -90 20z"
          fill="#FFFFFF"
          {...line}
        />
        <path d="M200 50 v50" {...line} />
      </Float>
    </>
  ),
  ciel: () => (
    <>
      <path d="M40 260 a160 160 0 0 1 320 0" fill="none" stroke="#E0707F" strokeWidth="18" />
      <path d="M60 260 a140 140 0 0 1 280 0" fill="none" stroke="#F2B84B" strokeWidth="18" />
      <path d="M80 260 a120 120 0 0 1 240 0" fill="none" stroke="#6FD3A8" strokeWidth="18" />
      <circle cx="300" cy="80" r="40" fill="#FFD84D" {...line} />
      <Face x={300} y={78} s={0.8} />
      <Float d={4} y={6}>
        <path
          d="M70 120 q0 -30 30 -30 q10 -25 40 -20 q25 -10 40 15 q30 0 30 30 z"
          fill="#FFFFFF"
          {...line}
        />
      </Float>
    </>
  ),
  volcan: () => (
    <>
      <Float d={1.6} y={16}>
        <circle cx="170" cy="60" r="14" fill="#FF7A3D" {...line} strokeWidth={4} />
        <circle cx="235" cy="45" r="11" fill="#FFC94D" {...line} strokeWidth={4} />
      </Float>
      <path d="M60 270 l100 -160 h80 l100 160z" fill="#A9765A" {...line} />
      <path
        d="M160 110 h80 l-10 30 q-15 20 -20 0 q-10 30 -25 5 q-10 20 -18 -10z"
        fill="#FF7A3D"
        {...line}
      />
      <Face x={200} y={200} s={0.9} />
    </>
  ),
  etoile: () => (
    <>
      <Float d={2.6} y={10}>
        <path
          d="M200 40 l34 70 l76 10 l-56 52 l14 76 l-68 -36 l-68 36 l14 -76 l-56 -52 l76 -10z"
          fill="#FFD84D"
          {...line}
        />
        <Face x={200} y={150} s={0.9} />
      </Float>
      <path
        d="M70 70 l6 14 l14 6 l-14 6 l-6 14 l-6 -14 l-14 -6 l14 -6z"
        fill="#FFFFFF"
        {...line}
        strokeWidth={4}
      />
      <path
        d="M330 220 l5 11 l11 5 l-11 5 l-5 11 l-5 -11 l-11 -5 l11 -5z"
        fill="#FFFFFF"
        {...line}
        strokeWidth={4}
      />
    </>
  ),
};

export function Art({ id, className = "" }: { id: ArtId; className?: string }) {
  const Scene = SCENES[id];
  return (
    <svg
      viewBox="0 0 400 300"
      preserveAspectRatio="xMidYMid slice"
      aria-hidden="true"
      data-art={id}
      className={`block h-full w-full ${className}`}
      style={{ background: BG[id] }}
    >
      <circle cx="40" cy="40" r="60" fill="#FFFFFF" opacity="0.35" />
      <circle cx="380" cy="290" r="80" fill="#FFFFFF" opacity="0.3" />
      <Scene />
    </svg>
  );
}
