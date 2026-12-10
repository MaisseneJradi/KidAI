import type { HTMLAttributes } from "react";

export function Card({ className = "", style, ...props }: HTMLAttributes<HTMLElement>) {
  return (
    <section
      className={`border border-ligne/70 bg-white p-5 shadow-doux ${className}`}
      style={{ borderRadius: "var(--radius-carte)", ...style }}
      {...props}
    />
  );
}
