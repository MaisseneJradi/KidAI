import { motion, useReducedMotion, type TargetAndTransition } from "framer-motion";
import { useTranslation } from "react-i18next";
import { Icon } from "./Icon";

export type KottyMood = "play" | "wave" | "think" | "wonder" | "reassure";

interface KottyProps {
  mood?: KottyMood;
  /** Hauteur en px (la largeur vaut 1,6 × la hauteur : trois poupées côte à côte). */
  size?: number;
  /** Assises (petites, à côté de la conversation) : un peu tassées. */
  sitting?: boolean;
  /** Elles crient « Kotty ! » dans trois petites bulles. */
  cheer?: boolean;
  className?: string;
}

/*
 * Kotty : trois petites poupées en feutrine, créations originales de KidAI
 * (illustrations générées pour le projet, public/kotty) :
 * - Pivoine (corail) : capuche à oreilles rondes, rayures, cœur cousu ;
 * - Pousse (menthe) : bonnet tricoté d'où sort une pousse, pois, feuille cousue ;
 * - Lumi (jaune) : bonnet bleu avec une petite lumière, pois blancs, étoile, un livre.
 */
const DOLLS = [
  { id: "pivoine", height: 0.86, color: "#A8322A" },
  { id: "pousse", height: 0.82, color: "#1F6B52" },
  { id: "lumi", height: 1, color: "#7A4F00" },
] as const;

const loop = (duration: number, extra: object = {}) => ({
  duration,
  repeat: Infinity,
  ease: "easeInOut" as const,
  ...extra,
});

/** Mouvement de chaque poupée (index 0, 1, 2) selon l'humeur. */
function dollMotion(mood: KottyMood, i: number): TargetAndTransition {
  switch (mood) {
    case "play":
      return {
        y: ["0%", "-14%", "0%", "0%"],
        scaleY: [1, 1.04, 0.92, 1],
        transition: loop(1.4, { times: [0, 0.3, 0.5, 1], delay: i * 0.22 }),
      };
    case "wave":
      return {
        rotate: i === 0 ? [0, -6, 6, 0] : [0, 2, 0],
        transition: loop(1.8, { delay: i * 0.3 }),
      };
    case "think":
      return { rotate: [0, i === 1 ? -6 : 5, 0], transition: loop(2.6, { delay: i * 0.4 }) };
    case "wonder":
      return {
        y: ["0%", "-8%", "0%"],
        scale: [1, 1.04, 1],
        transition: loop(0.9, { delay: i * 0.12 }),
      };
    case "reassure":
      // Pivoine et Lumi se penchent vers Pousse : un câlin.
      return {
        rotate: i === 0 ? [4, 9, 4] : i === 2 ? [-4, -9, -4] : [0, 0, 0],
        transition: loop(2.6),
      };
  }
}

/** Kotty, l'assistant de KidAI : trois petites poupées en feutrine (créations originales). */
export function Kotty({
  mood = "wave",
  size = 120,
  sitting = false,
  cheer = false,
  className,
}: KottyProps) {
  const { t } = useTranslation();
  const reduce = useReducedMotion();
  const h = (d: (typeof DOLLS)[number]) => d.height * (sitting ? 88 : 96);
  return (
    <div
      role="img"
      aria-label={t("kotty.label")}
      data-mood={mood}
      data-sitting={sitting || undefined}
      data-cheer={cheer || undefined}
      style={{
        width: Math.round(size * 1.6),
        aspectRatio: "1.6 / 1",
        containerType: "inline-size",
      }}
      className={`relative max-w-full select-none ${className ?? ""}`}
    >
      {/* ombre douce au sol */}
      <span
        aria-hidden="true"
        className="absolute inset-x-[6%] bottom-0 h-[7%] rounded-[50%] bg-encre/20 blur-[3px]"
      />
      <div className="absolute inset-0 flex items-end justify-center">
        {DOLLS.map((d, i) => (
          <motion.div
            key={d.id}
            className="relative -mx-[2.5%] flex h-full items-end justify-center"
            style={{ transformOrigin: "50% 100%", zIndex: i === 1 ? 2 : 1 }}
            animate={reduce ? undefined : dollMotion(mood, i)}
          >
            <img
              src={`/kotty/${d.id}.webp`}
              alt=""
              aria-hidden="true"
              draggable={false}
              style={{
                height: `${h(d)}%`,
                transform: sitting ? "scaleY(0.95)" : undefined,
                transformOrigin: "50% 100%",
              }}
              className="w-auto max-w-none drop-shadow-[0_4px_6px_rgb(31_42_60/0.18)]"
            />

            {/* Elles crient « Kotty ! » */}
            {cheer && (
              <motion.span
                initial={{ opacity: 0, scale: 0.6, y: 6 }}
                animate={{ opacity: 1, scale: 1, y: 0 }}
                transition={{ type: "spring", stiffness: 260, damping: 18, delay: 0.1 + i * 0.15 }}
                style={{
                  color: d.color,
                  bottom: `${h(d) + 2}%`,
                  fontSize: "clamp(9px, 5cqw, 18px)",
                }}
                className="absolute left-1/2 -translate-x-1/2 rounded-full bg-white px-[0.7em] py-[0.25em] font-extrabold whitespace-nowrap shadow-doux"
              >
                {t("trio.cheer")}
              </motion.span>
            )}
          </motion.div>
        ))}
      </div>

      {/* Étincelles d'émerveillement */}
      {mood === "wonder" && (
        <motion.span
          aria-hidden="true"
          className="absolute inset-0 text-soleil"
          animate={reduce ? undefined : { opacity: [0, 1, 0], transition: loop(1.2) }}
        >
          <Icon name="sparkle" size={18} className="absolute start-[2%] top-[18%]" />
          <Icon name="sparkle" size={14} className="absolute end-[2%] top-[8%]" />
        </motion.span>
      )}
    </div>
  );
}
