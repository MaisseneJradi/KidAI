import { useTranslation } from "react-i18next";
import { useHistory } from "../api/hooks";
import { Badge } from "../components/Badge";
import { Icon } from "../components/Icon";
import { BADGES, earnedBadges } from "../lib/badges";
import { useAppStore } from "../store/useAppStore";

export default function Badges() {
  const { t } = useTranslation();
  const childId = useAppStore((s) => s.currentChildId);
  const history = useHistory(childId).data ?? [];
  const earned = earnedBadges(history);

  return (
    <div className="flex flex-col gap-5">
      <h1 className="text-3xl font-extrabold tracking-tight">{t("badges.title")}</h1>
      <p className="max-w-[60ch] text-encre-doux">{t("badges.intro")}</p>
      <p className="inline-flex items-center gap-2 self-start rounded-full bg-soleil-pale px-4 py-2 text-lg font-bold text-attention">
        <Icon name="star" size={22} />
        {t("badges.stars", { count: history.length })}
      </p>
      <ul className="grid grid-cols-2 gap-3 sm:grid-cols-3">
        {BADGES.map((b, i) => (
          <Badge
            key={b.id}
            index={i}
            icon={b.icon}
            name={t(`badges.items.${b.id}.name`)}
            description={t(`badges.items.${b.id}.desc`)}
            unlocked={earned.has(b.id)}
          />
        ))}
      </ul>
    </div>
  );
}
