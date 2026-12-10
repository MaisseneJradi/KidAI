import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { Icon } from "./Icon";

/** Retour à la page d'accueil (présentation du produit), présent sur tous les écrans. */
export function HomeButton({ compact = false }: { compact?: boolean }) {
  const { t } = useTranslation();
  return (
    <Link
      to="/"
      aria-label={compact ? t("nav.home") : undefined}
      className="inline-flex min-h-11 min-w-11 items-center justify-center gap-2 rounded-full border border-ligne bg-white px-3 font-bold transition-colors duration-200 hover:border-ciel/50 sm:px-4"
    >
      <Icon name="home" size={18} />
      {!compact && <span className="hidden sm:inline">{t("nav.home")}</span>}
    </Link>
  );
}
