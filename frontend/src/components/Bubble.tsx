import { motion, useReducedMotion } from "framer-motion";
import type { ReactNode } from "react";
import { RESSORT } from "../lib/motion";

type From = "kotty" | "child" | "gentle";

const styles: Record<From, string> = {
  kotty: "bg-white self-start rounded-ss-md border border-ligne/70",
  gentle: "bg-white self-start rounded-ss-md border-2 border-menthe/50",
  child: "bg-rose self-end rounded-se-md",
};

/** Bulle de dialogue qui « rebondit » doucement en apparaissant, du côté de qui parle. */
export function Bubble({ from, children }: { from: From; children: ReactNode }) {
  const reduce = useReducedMotion();
  return (
    <motion.div
      initial={reduce ? false : { opacity: 0, y: 10, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={RESSORT}
      className={`max-w-[85%] px-4 py-3 text-encre shadow-doux ${styles[from]}`}
      style={{
        borderRadius: "var(--radius-bulle)",
        transformOrigin: from === "child" ? "100% 100%" : "0% 100%",
      }}
      data-from={from}
    >
      {children}
    </motion.div>
  );
}
