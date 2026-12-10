import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import { useNewAlertsCount } from "../api/hooks";
import { Icon } from "./Icon";

/** Lien vers l'espace parent, avec un badge rouge qui pulse quand des alertes n'ont pas été vues. */
export function ParentLink({ label, className }: { label: string; className: string }) {
  const { t } = useTranslation();
  const count = useNewAlertsCount();
  return (
    <Link to="/parent" className={className}>
      <Icon name="lock" size={18} />
      {label}
      {count > 0 && (
        <span
          className="ms-1 inline-flex min-w-6 animate-halo items-center justify-center rounded-full bg-alerte px-2 text-sm font-extrabold text-white"
          aria-label={t("parent.newAlerts", { count })}
          role="status"
        >
          {count}
        </span>
      )}
    </Link>
  );
}
