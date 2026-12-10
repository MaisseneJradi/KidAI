import { useTranslation } from "react-i18next";

/**
 * Logo KidAI : l'emblème (tête de Lumi, une des poupées de Kotty, public/brand/emblem.png)
 * et le nom en police arrondie. `light` : texte clair pour un décor foncé.
 */
export function Logo({
  height = 36,
  light = false,
  className = "",
}: {
  height?: number;
  light?: boolean;
  className?: string;
}) {
  const { t } = useTranslation();
  return (
    <span
      role="img"
      aria-label={t("app.name")}
      dir="ltr"
      className={`inline-flex items-center gap-[0.3em] select-none ${className}`}
      style={{ fontSize: height * 0.62 }}
    >
      <img
        src="/brand/emblem.png"
        alt=""
        width={height}
        height={height}
        draggable={false}
        className="block rounded-full shadow-[0_2px_6px_rgb(31_42_60/0.18)]"
      />
      <span
        aria-hidden="true"
        className={`font-display leading-none font-bold tracking-tight ${light ? "text-white" : "text-encre"}`}
      >
        Kid<span className={light ? "text-soleil" : "text-ciel-fonce"}>AI</span>
      </span>
    </span>
  );
}
