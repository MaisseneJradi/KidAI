import { motion } from "framer-motion";
import { useTranslation } from "react-i18next";
import { RESSORT } from "../lib/motion";
import { Icon, type IconName } from "./Icon";

interface BadgeProps {
  icon: IconName;
  name: string;
  description: string;
  unlocked: boolean;
  index?: number;
}

/** Badge de curiosité : une médaille dessinée. L'état est écrit en toutes lettres, pas seulement en couleur. */
export function Badge({ icon, name, description, unlocked, index = 0 }: BadgeProps) {
  const { t } = useTranslation();
  return (
    <motion.li
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      transition={{ ...RESSORT, delay: index * 0.06 }}
      className={`flex flex-col items-center gap-2 border p-5 text-center ${
        unlocked ? "border-ligne/70 bg-white shadow-doux" : "border-dashed border-ligne bg-papier"
      }`}
      style={{ borderRadius: "var(--radius-carte)" }}
      data-unlocked={unlocked}
    >
      <motion.span
        aria-hidden="true"
        whileHover={unlocked ? { rotate: [0, -8, 8, 0], scale: 1.06 } : undefined}
        transition={{ duration: 0.5 }}
        className={`flex h-16 w-16 items-center justify-center rounded-full ${
          unlocked ? "bg-soleil text-encre ring-4 ring-soleil-pale" : "bg-ligne/50 text-encre-doux"
        }`}
      >
        <Icon name={unlocked ? icon : "lock"} size={28} />
      </motion.span>
      <span className="font-bold">{name}</span>
      <span className="text-sm text-encre-doux">{description}</span>
      <span
        className={`mt-1 inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-sm font-bold ${
          unlocked ? "bg-menthe-pale text-succes" : "text-encre-doux"
        }`}
      >
        {unlocked && <Icon name="check" size={14} />}
        {unlocked ? t("badges.unlocked") : t("badges.locked")}
      </span>
    </motion.li>
  );
}
