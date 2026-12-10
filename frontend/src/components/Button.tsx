import type { ButtonHTMLAttributes } from "react";

type Variant = "primary" | "secondary" | "soft" | "danger";

const variants: Record<Variant, string> = {
  primary: "relief-btn bg-ciel-fonce text-white hover:bg-[#244f8a]",
  secondary: "relief-btn bg-soleil text-encre hover:bg-[#eaab33]",
  soft: "border border-ligne bg-white text-encre hover:border-ciel/50 hover:bg-papier",
  danger: "border border-alerte/30 bg-alerte-fond text-alerte hover:border-alerte/60",
};

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: Variant;
}

/** Bouton arrondi, cible tactile ≥ 48 px. Même transition partout (--ease-doux). */
export function Button({
  variant = "primary",
  className = "",
  type = "button",
  ...props
}: ButtonProps) {
  return (
    <button
      type={type}
      className={`inline-flex min-h-12 items-center justify-center gap-2 rounded-full px-5 py-2 font-extrabold transition-[transform,box-shadow,background-color,border-color] duration-200 ease-(--ease-doux) disabled:pointer-events-none disabled:opacity-50 ${variants[variant]} ${className}`}
      {...props}
    />
  );
}
