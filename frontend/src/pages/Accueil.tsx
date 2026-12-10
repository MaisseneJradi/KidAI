import { motion } from "framer-motion";
import { useTranslation } from "react-i18next";
import { useNavigate } from "react-router-dom";
import { useChildren } from "../api/hooks";
import { Avatar } from "../components/Avatar";
import { Kotty } from "../components/Kotty";
import { Logo } from "../components/Logo";
import { Notice } from "../components/Notice";
import { HomeButton } from "../components/HomeButton";
import { ParentLink } from "../components/ParentLink";
import { Garden } from "../components/Garden";
import { Icon } from "../components/Icon";
import { useCheerLoop } from "../lib/useCheerLoop";
import { Link } from "react-router-dom";
import { entree, entreeListe, RESSORT_KOTTY } from "../lib/motion";
import { useAppStore } from "../store/useAppStore";

export default function Accueil() {
  const { t } = useTranslation();
  const navigate = useNavigate();
  const selectChild = useAppStore((s) => s.selectChild);
  const { data: children, isLoading } = useChildren();
  const cheer = useCheerLoop();

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col gap-8 px-4 py-5">
      <header className="flex items-center justify-between gap-3">
        <Link to="/" aria-label={t("nav.home")}>
          <Logo height={36} />
        </Link>
        <div className="flex items-center gap-2">
          <HomeButton />
          <ParentLink
            label={t("home.parent")}
            className="flex min-h-11 items-center gap-2 rounded-full border border-ligne bg-white px-4 font-bold transition-colors duration-200 hover:border-ciel/50"
          />
        </div>
      </header>

      <Garden className="aspect-[16/8] rounded-[var(--radius-carte)] border border-ligne/70 shadow-doux sm:aspect-[16/7]">
        <div className="absolute inset-x-0 bottom-[6%] flex items-end justify-center gap-6 sm:gap-10">
          <motion.div
            initial={{ scale: 0.5, opacity: 0, y: 20 }}
            animate={{ scale: 1, opacity: 1, y: 0 }}
            transition={RESSORT_KOTTY}
          >
            <Kotty mood="play" size={120} cheer={cheer} />
          </motion.div>
        </div>
      </Garden>

      <motion.div {...entree} className="text-center">
        <h1 className="text-4xl font-extrabold tracking-tight">{t("home.title")}</h1>
        <p className="mt-2 text-lg text-encre-doux">{t("home.subtitle")}</p>
      </motion.div>

      {isLoading && <p className="text-center text-encre-doux">{t("common.loading")}</p>}
      {children?.length === 0 && (
        <Notice tone="info" className="mx-auto max-w-md">
          {t("home.empty")}
        </Notice>
      )}

      <ul className="grid w-full grid-cols-2 gap-4 sm:grid-cols-3">
        {children?.map((child, i) => (
          <motion.li key={child.id} {...entreeListe(i)}>
            <button
              type="button"
              onClick={() => {
                selectChild(child.id);
                navigate("/chat");
              }}
              className="flex w-full flex-col items-center gap-2 border border-ligne/70 bg-white p-5 shadow-doux transition-[transform,box-shadow,border-color] duration-200 ease-(--ease-doux) hover:-translate-y-1 hover:border-ciel/40 hover:shadow-haut active:scale-[0.98]"
              style={{ borderRadius: "var(--radius-carte)" }}
            >
              <Avatar emoji={child.avatar} size="lg" />
              <span className="text-xl font-extrabold">{child.first_name}</span>
              <span className="text-sm font-semibold text-encre-doux">
                {t("age", { count: child.age })}
              </span>
            </button>
          </motion.li>
        ))}
        {children && (
          <motion.li {...entreeListe(children.length)}>
            <Link
              to="/parent?ajouter=1"
              className="flex h-full min-h-40 w-full flex-col items-center justify-center gap-2 border-2 border-dashed border-ciel/40 bg-white/60 p-5 font-extrabold text-ciel-fonce transition-[transform,border-color,background-color] duration-200 ease-(--ease-doux) hover:-translate-y-1 hover:border-ciel-fonce hover:bg-white"
              style={{ borderRadius: "var(--radius-carte)" }}
            >
              <span className="flex h-14 w-14 items-center justify-center rounded-full bg-brume">
                <Icon name="plus" size={28} />
              </span>
              {t("parent.addChild")}
              <span className="flex items-center gap-1 text-xs font-semibold text-encre-doux">
                <Icon name="lock" size={12} />
                {t("home.parent")}
              </span>
            </Link>
          </motion.li>
        )}
      </ul>
    </div>
  );
}
