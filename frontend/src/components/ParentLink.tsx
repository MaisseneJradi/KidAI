import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { useNewAlertsCount } from "../api/hooks";

/** Lien vers l'espace parent, avec un badge rouge quand des alertes n'ont pas été vues. */
export function ParentLink({ label, className }: { label: string; className: string }) {
  const { t } = useTranslation();
  const count = useNewAlertsCount();
  return (
    <Link to="/parent" className={className}>
      <span aria-hidden="true">🔐</span>
      {label}
      {count > 0 && (
        <span
          className="ms-1 inline-flex min-w-6 items-center justify-center rounded-full bg-red-600 px-2 text-sm font-bold text-white"
          aria-label={t("parent.newAlerts", { count })}
          role="status"
        >
          {count}
        </span>
      )}
    </Link>
  );
}
