import { motion } from "framer-motion";
import { useTranslation } from "react-i18next";
import { Link, Navigate, NavLink, useLocation, useOutlet } from "react-router-dom";
import { useChildren } from "../api/hooks";
import { entree, RESSORT } from "../lib/motion";
import { useAppStore } from "../store/useAppStore";
import { Avatar } from "./Avatar";
import { Icon, type IconName } from "./Icon";
import { HomeButton } from "./HomeButton";
import { Logo } from "./Logo";

const tabs: { to: string; icon: IconName; key: string }[] = [
  { to: "/chat", icon: "chat", key: "nav.chat" },
  { to: "/decouvertes", icon: "compass", key: "nav.discoveries" },
  { to: "/badges", icon: "medal", key: "nav.badges" },
  { to: "/reglages", icon: "settings", key: "nav.settings" },
];

/** Cadre des écrans enfant : en-tête + navigation (barre flottante en bas sur téléphone, en haut sur ordinateur). */
export function ChildLayout() {
  const { t } = useTranslation();
  const { pathname } = useLocation();
  const outlet = useOutlet();
  const childId = useAppStore((s) => s.currentChildId);
  const { data: children, isLoading } = useChildren();
  const child = children?.find((c) => c.id === childId);

  if (!childId || (!isLoading && !child)) return <Navigate to="/profils" replace />;

  return (
    <div className="mx-auto flex min-h-dvh max-w-3xl flex-col">
      <header className="flex items-center justify-between gap-3 px-4 pt-3 pb-1">
        <Link
          to="/profils"
          className="flex min-h-12 items-center gap-2 rounded-full border border-transparent py-1 ps-1 pe-4 font-bold transition-colors duration-200 hover:border-ligne hover:bg-white"
          aria-label={t("nav.switchProfile")}
        >
          {child && <Avatar emoji={child.avatar} />}
          <span>{child?.first_name}</span>
        </Link>
        <div className="flex items-center gap-2">
          <Link to="/" aria-label={t("nav.home")} className="hidden sm:block">
            <Logo height={32} />
          </Link>
          <HomeButton compact />
        </div>
      </header>

      <nav
        aria-label={t("nav.label")}
        className="fixed inset-x-3 bottom-[max(0.75rem,env(safe-area-inset-bottom))] z-20 md:static md:mx-auto md:mt-2 md:w-full md:px-4"
      >
        <ul className="mx-auto flex max-w-md gap-1 rounded-full border border-ligne/80 bg-white/95 p-1.5 shadow-haut backdrop-blur md:max-w-none md:shadow-doux">
          {tabs.map((tab) => (
            <li key={tab.to} className="relative min-w-0 flex-1 md:flex-none">
              <NavLink
                to={tab.to}
                className={({ isActive }) =>
                  `relative flex min-h-14 flex-col items-center justify-center gap-0.5 rounded-full px-2 text-xs font-bold transition-colors duration-200 sm:text-sm md:min-h-11 md:flex-row md:gap-2 md:px-4 md:text-base ${
                    isActive ? "text-white" : "text-encre-doux hover:text-encre"
                  }`
                }
              >
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="nav-pill"
                        transition={RESSORT}
                        className="absolute inset-0 rounded-full bg-ciel-fonce"
                      />
                    )}
                    <Icon name={tab.icon} size={22} className="relative" />
                    <span className="relative">{t(tab.key)}</span>
                  </>
                )}
              </NavLink>
            </li>
          ))}
        </ul>
      </nav>

      <main className="flex flex-1 flex-col px-4 pt-3 pb-32 md:pb-8">
        <motion.div key={pathname} {...entree} className="flex flex-1 flex-col">
          {outlet}
        </motion.div>
      </main>
    </div>
  );
}
