import type { ComponentProps } from "react";
import { useTranslation } from "react-i18next";
import type { Lang } from "../api/types";
import { Card } from "../components/Card";
import { Icon } from "../components/Icon";
import { ParentLink } from "../components/ParentLink";
import { useAppStore, type ThemeChoice } from "../store/useAppStore";

const LANGS: Lang[] = ["fr", "ar"];
const THEMES: ThemeChoice[] = ["auto", "small", "middle", "teen"];

function Choice({ selected, ...props }: { selected: boolean } & ComponentProps<"button">) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      className={`min-h-12 rounded-full border px-5 font-bold transition-colors duration-200 ${
        selected
          ? "border-ciel-fonce bg-ciel-fonce text-white"
          : "border-ligne bg-white hover:border-ciel/50"
      }`}
      {...props}
    />
  );
}

export default function Reglages() {
  const { t } = useTranslation();
  const { lang, setLang, sounds, setSounds, theme, setTheme } = useAppStore();

  return (
    <div className="flex flex-col gap-4">
      <h1 className="text-3xl font-extrabold tracking-tight">{t("settings.title")}</h1>

      <Card aria-labelledby="set-lang">
        <h2 id="set-lang" className="mb-3 flex items-center gap-2 text-xl font-bold">
          <Icon name="globe" size={22} className="text-ciel-fonce" />
          {t("settings.language")}
        </h2>
        <div className="flex flex-wrap gap-2">
          {LANGS.map((l) => (
            <Choice key={l} selected={lang === l} onClick={() => setLang(l)} lang={l}>
              {t(`languages.${l}`)}
            </Choice>
          ))}
        </div>
      </Card>

      <Card aria-labelledby="set-sounds">
        <label className="flex min-h-12 cursor-pointer items-center justify-between gap-4">
          <span>
            <span id="set-sounds" className="flex items-center gap-2 text-xl font-bold">
              <Icon name="volume" size={22} className="text-ciel-fonce" />
              {t("settings.sounds")}
            </span>
            <span className="text-sm text-encre-doux">{t("settings.soundsHint")}</span>
          </span>
          <input
            type="checkbox"
            role="switch"
            checked={sounds}
            onChange={(e) => setSounds(e.target.checked)}
            className="relative h-8 w-14 shrink-0 cursor-pointer appearance-none rounded-full bg-ligne transition-colors duration-200 before:absolute before:start-1 before:top-1 before:h-6 before:w-6 before:rounded-full before:bg-white before:shadow-doux before:transition-transform before:duration-200 before:ease-(--ease-doux) checked:bg-menthe checked:before:translate-x-6 rtl:checked:before:-translate-x-6"
          />
        </label>
      </Card>

      <Card aria-labelledby="set-theme">
        <h2 id="set-theme" className="mb-3 flex items-center gap-2 text-xl font-bold">
          <Icon name="palette" size={22} className="text-ciel-fonce" />
          {t("settings.theme")}
        </h2>
        <div className="flex flex-wrap gap-2">
          {THEMES.map((th) => (
            <Choice key={th} selected={theme === th} onClick={() => setTheme(th)}>
              {t(`settings.themes.${th}`)}
            </Choice>
          ))}
        </div>
      </Card>

      <ParentLink
        label={t("settings.parent")}
        className="flex min-h-12 items-center gap-2 self-start rounded-full border border-ligne bg-white px-4 font-bold transition-colors duration-200 hover:border-ciel/50"
      />
    </div>
  );
}
