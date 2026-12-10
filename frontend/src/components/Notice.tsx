import { motion } from "framer-motion";
import type { ReactNode } from "react";
import { RESSORT } from "../lib/motion";
import { Icon, type IconName } from "./Icon";

export type Tone = "info" | "success" | "warning" | "danger" | "care";

const TONES: Record<Tone, { box: string; badge: string; icon: IconName }> = {
  info: {
    box: "border-ciel/30 bg-brume text-encre",
    badge: "bg-white text-ciel-fonce",
    icon: "sparkle",
  },
  success: {
    box: "border-menthe/40 bg-menthe-pale text-succes",
    badge: "bg-white text-succes",
    icon: "check",
  },
  warning: {
    box: "border-soleil/60 bg-attention-fond text-attention",
    badge: "bg-white text-attention",
    icon: "bell",
  },
  danger: {
    box: "border-alerte/35 bg-alerte-fond text-alerte",
    badge: "bg-white text-alerte",
    icon: "alert",
  },
  // Pour l'enfant : rassurant, jamais alarmant.
  care: {
    box: "border-menthe/40 bg-menthe-pale text-succes",
    badge: "bg-white text-succes",
    icon: "shield",
  },
};

interface NoticeProps {
  tone?: Tone;
  icon?: IconName;
  title?: ReactNode;
  children?: ReactNode;
  /** Message important : l'icône « sonne » une fois à l'apparition. */
  important?: boolean;
  role?: "alert" | "status";
  className?: string;
  action?: ReactNode;
}

/** Encadré d'information ou d'alerte : bordure complète, fond teinté, icône en tête. */
export function Notice({
  tone = "info",
  icon,
  title,
  children,
  important,
  role,
  className = "",
  action,
}: NoticeProps) {
  const t = TONES[tone];
  return (
    <motion.div
      role={role}
      initial={{ opacity: 0, y: 6, scale: 0.98 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={RESSORT}
      data-tone={tone}
      className={`flex items-start gap-3 rounded-2xl border p-3 ${t.box} ${className}`}
    >
      <span
        className={`mt-0.5 inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full shadow-doux ${t.badge} ${
          important ? "animate-sonne" : ""
        }`}
      >
        <Icon name={icon ?? t.icon} size={18} />
      </span>
      <div className="min-w-0 flex-1 self-center">
        {title && <p className="font-bold">{title}</p>}
        {children && <div className={title ? "mt-0.5" : ""}>{children}</div>}
      </div>
      {action && <div className="shrink-0 self-center">{action}</div>}
    </motion.div>
  );
}
