import { motion } from "framer-motion";
import { useEffect, useRef, useState, type FormEvent, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { Link, useNavigate } from "react-router-dom";
import { ApiError } from "../api/client";
import { useAuth } from "../api/hooks";
import { ACTIONS, TOPICS, type Action, type Lang } from "../api/types";
import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { Icon, type IconName } from "../components/Icon";
import { Garden } from "../components/Garden";
import { Kotty } from "../components/Kotty";
import { useCheerLoop } from "../lib/useCheerLoop";
import { ZoomStory } from "../components/landing/ZoomStory";
import { Logo } from "../components/Logo";
import { Notice } from "../components/Notice";
import { Art } from "../components/Art";
import { TOPIC_ART } from "../lib/art";
import { EASE_DOUX, entreeListe } from "../lib/motion";
import { useAppStore } from "../store/useAppStore";

const fieldClass =
  "min-h-12 w-full rounded-2xl border border-ligne bg-papier px-4 transition-colors duration-200 hover:border-ciel/50 focus:border-ciel-fonce focus:bg-white focus:outline-none";

const ACTION_STYLE: Record<Action, { icon: IconName; chip: string }> = {
  ALLOW: { icon: "check", chip: "bg-menthe-pale text-succes" },
  REWRITE: { icon: "heart", chip: "bg-rose text-alerte" },
  REDIRECT: { icon: "compass", chip: "bg-brume text-ciel-fonce" },
  ASK_ADULT: { icon: "shield", chip: "bg-attention-fond text-attention" },
  BLOCK: { icon: "lock", chip: "bg-alerte-fond text-alerte" },
};

const ADAPT_ICONS: IconName[] = ["palette", "globe", "book", "heart"];

function errorKey(error: unknown, mode: "login" | "register"): string {
  if (!(error instanceof ApiError)) return "auth.errorGeneric";
  if (error.status === 401) return "auth.errorLogin";
  if (error.status === 409) return "auth.errorExists";
  if (error.status === 422) return mode === "login" ? "auth.errorLogin" : "auth.errorInvalid";
  return "auth.errorGeneric";
}

/** Section qui apparaît une fois, doucement, quand elle entre à l'écran. */
function Section({
  id,
  children,
  className = "",
}: {
  id?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <motion.section
      id={id}
      initial={{ opacity: 0, y: 28 }}
      whileInView={{ opacity: 1, y: 0 }}
      viewport={{ once: true, margin: "-80px" }}
      transition={{ duration: 0.7, ease: EASE_DOUX }}
      className={`mx-auto w-full max-w-6xl scroll-mt-24 px-5 ${className}`}
    >
      {children}
    </motion.section>
  );
}

function LangSwitch({ dark }: { dark: boolean }) {
  const { lang, setLang } = useAppStore();
  const next: Lang = lang === "fr" ? "ar" : "fr";
  return (
    <button
      type="button"
      onClick={() => setLang(next)}
      lang={next}
      className={`inline-flex min-h-11 items-center gap-2 rounded-full border px-4 font-bold transition-colors duration-300 ${
        dark
          ? "border-white/25 text-white hover:bg-white/10"
          : "border-ligne bg-white hover:border-ciel/50"
      }`}
    >
      <Icon name="globe" size={18} />
      {next === "ar" ? "العربية" : "Français"}
    </button>
  );
}

/** En-tête fixe, clair (le mode sombre reste possible pour un décor foncé). */
function LandingNav({ dark, onLogin }: { dark: boolean; onLogin: () => void }) {
  const { t } = useTranslation();
  const signedIn = useAppStore((s) => s.token !== null);
  const linkClass = dark
    ? "text-white/85 hover:bg-white/10 hover:text-white"
    : "text-encre-doux hover:bg-white hover:text-encre";
  return (
    <header
      className={`fixed inset-x-0 top-0 z-40 transition-[background-color,border-color] duration-300 ${
        dark
          ? "border-b border-white/10 bg-[#0b1220]/30 backdrop-blur-md"
          : "border-b border-ligne/60 bg-creme/90 backdrop-blur-md"
      }`}
    >
      <div className="mx-auto flex max-w-6xl items-center justify-between gap-3 px-5 py-3">
        <Link to="/" aria-label={t("nav.home")}>
          <Logo height={38} light={dark} />
        </Link>
        <nav aria-label={t("nav.label")} className="hidden items-center gap-1 lg:flex">
          {(["how", "safety", "parents"] as const).map((k) => (
            <a
              key={k}
              href={`#${k}`}
              className={`rounded-full px-4 py-2 font-bold transition-colors duration-200 ${linkClass}`}
            >
              {t(`landing.nav.${k}`)}
            </a>
          ))}
        </nav>
        <div className="flex items-center gap-2">
          <LangSwitch dark={dark} />
          {signedIn ? (
            <>
              <Link
                to="/parent"
                className={`hidden min-h-11 items-center gap-2 rounded-full px-4 font-bold transition-colors duration-200 sm:inline-flex ${linkClass}`}
              >
                <Icon name="lock" size={18} />
                {t("landing.nav.parent")}
              </Link>
              <Link
                to="/profils"
                className="relief-btn inline-flex min-h-11 items-center gap-2 rounded-full bg-soleil px-5 font-extrabold text-encre"
              >
                {t("landing.nav.start")}
                <Icon name="arrow" size={18} className="rtl:-scale-x-100" />
              </Link>
            </>
          ) : (
            <a
              href="#connexion"
              onClick={(e) => {
                e.preventDefault();
                onLogin();
              }}
              className="relief-btn inline-flex min-h-11 items-center rounded-full bg-soleil px-5 font-extrabold text-encre"
            >
              {t("landing.nav.login")}
            </a>
          )}
        </div>
      </div>
    </header>
  );
}

/** Le texte du premier écran : titre, description, actions, et quatre faits sur le produit. */
function HeroContent({ onRegister }: { onRegister: () => void }) {
  const { t } = useTranslation();
  const signedIn = useAppStore((s) => s.token !== null);
  const facts = t("landing.hero.facts", { returnObjects: true }) as {
    value: string;
    label: string;
  }[];
  const enter = (d: number) => ({
    initial: { opacity: 0, y: 18 },
    animate: { opacity: 1, y: 0 },
    transition: { duration: 0.8, ease: EASE_DOUX, delay: d },
  });
  return (
    <div className="mx-auto flex h-full w-full max-w-6xl flex-col px-5 pt-[clamp(5.5rem,13vh,9rem)] pb-5 xl:max-w-7xl">
      <div className="relief max-w-2xl rounded-[2rem] bg-white/80 p-6 backdrop-blur-xl sm:p-8">
        <motion.h1
          id="hero-title"
          {...enter(0.05)}
          className="text-[clamp(1.9rem,min(4.2vw,6.5vh),3.4rem)] leading-[1.08] font-bold"
        >
          {t("landing.hero.title")}
        </motion.h1>
        <motion.p {...enter(0.18)} className="mt-4 font-semibold text-encre-doux sm:text-lg">
          {t("landing.hero.text")}
        </motion.p>
        <motion.div {...enter(0.3)} className="mt-6 flex flex-wrap gap-3">
          {signedIn ? (
            <Link
              to="/profils"
              className="relief-btn inline-flex min-h-13 items-center gap-2 rounded-full bg-soleil px-7 text-lg font-extrabold text-encre"
            >
              {t("landing.hero.start")}
              <Icon name="arrow" size={20} className="rtl:-scale-x-100" />
            </Link>
          ) : (
            <a
              href="#connexion"
              onClick={(e) => {
                e.preventDefault();
                onRegister();
              }}
              className="relief-btn inline-flex min-h-13 items-center gap-2 rounded-full bg-soleil px-7 text-lg font-extrabold text-encre"
            >
              {t("landing.hero.cta")}
            </a>
          )}
          <a
            href="#how"
            className="relief-btn inline-flex min-h-13 items-center rounded-full bg-white px-7 text-lg font-bold text-encre"
          >
            {t("landing.hero.secondary")}
          </a>
        </motion.div>
      </div>
      <motion.dl
        {...enter(0.45)}
        className="mt-auto hidden shrink-0 grid-cols-2 gap-3 sm:grid lg:max-w-[calc(100%-22rem)] lg:grid-cols-4"
      >
        {facts.map((f) => (
          <div
            key={f.value}
            className="relief flex flex-col-reverse gap-0.5 rounded-2xl bg-white px-4 py-3"
          >
            <dt className="text-sm font-semibold text-encre-doux">{f.label}</dt>
            <dd className="font-display text-xl font-bold">{f.value}</dd>
          </div>
        ))}
      </motion.dl>
      <p className="mx-auto mt-auto flex items-center justify-center gap-2 rounded-full bg-white/90 px-4 py-1 text-sm font-bold text-encre sm:mt-4">
        <motion.span
          animate={{ y: [0, 5, 0] }}
          transition={{ duration: 1.6, repeat: Infinity, ease: "easeInOut" }}
          className="inline-flex"
        >
          <Icon name="back" size={16} className="-rotate-90" />
        </motion.span>
        {t("landing.story.scroll")}
      </p>
    </div>
  );
}

function AuthCard({
  mode,
  setMode,
}: {
  mode: "login" | "register";
  setMode: (m: "login" | "register") => void;
}) {
  const { t } = useTranslation();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [pin, setPin] = useState("");
  const auth = useAuth(mode);

  const submit = (e: FormEvent) => {
    e.preventDefault();
    auth.mutate({ email, password, pin });
  };

  const switchMode = () => {
    auth.reset();
    setMode(mode === "login" ? "register" : "login");
  };

  return (
    <Card className="w-full p-6 sm:p-8">
      <h2 className="text-2xl font-extrabold">{t("auth.title")}</h2>
      <p className="mt-1 text-encre-doux">{t("auth.subtitle")}</p>
      <form onSubmit={submit} className="mt-6 flex flex-col gap-4">
        <h3 className="text-lg font-bold">
          {t(mode === "login" ? "auth.login" : "auth.register")}
        </h3>
        <label className="flex flex-col gap-1.5 font-semibold">
          {t("auth.email")}
          <input
            type="email"
            required
            autoComplete="email"
            value={email}
            onChange={(e) => setEmail(e.target.value)}
            className={fieldClass}
            dir="ltr"
          />
        </label>
        <label className="flex flex-col gap-1.5 font-semibold">
          {t("auth.password")}
          <input
            type="password"
            required
            minLength={mode === "register" ? 8 : undefined}
            autoComplete={mode === "login" ? "current-password" : "new-password"}
            value={password}
            onChange={(e) => setPassword(e.target.value)}
            className={fieldClass}
            dir="ltr"
          />
          {mode === "register" && (
            <span className="text-sm font-normal text-encre-doux">{t("auth.passwordHint")}</span>
          )}
        </label>
        {mode === "register" && (
          <label className="flex flex-col gap-1.5 font-semibold">
            {t("auth.pin")}
            <input
              type="password"
              required
              inputMode="numeric"
              pattern="\d{4}"
              maxLength={4}
              autoComplete="off"
              value={pin}
              onChange={(e) => setPin(e.target.value.replace(/\D/g, ""))}
              className={`${fieldClass} tracking-[0.5em]`}
              dir="ltr"
            />
            <span className="text-sm font-normal text-encre-doux">{t("auth.pinHelp")}</span>
          </label>
        )}
        {auth.isError && (
          <Notice tone="danger" role="alert" important>
            {t(errorKey(auth.error, mode))}
          </Notice>
        )}
        <Button type="submit" disabled={auth.isPending} className="mt-1">
          {t(mode === "login" ? "auth.login" : "auth.register")}
        </Button>
      </form>
      <button
        type="button"
        onClick={switchMode}
        className="mt-4 min-h-12 w-full rounded-full font-bold text-ciel-fonce underline-offset-4 hover:underline"
      >
        {t(mode === "login" ? "auth.toRegister" : "auth.toLogin")}
      </button>
    </Card>
  );
}

/** Parent déjà connecté : accès direct aux profils et à l'espace parent. */
function SignedInCard() {
  const { t } = useTranslation();
  const logout = useAppStore((s) => s.logout);
  return (
    <Card className="w-full p-6 sm:p-8">
      <h2 className="text-2xl font-extrabold">{t("landing.signed.title")}</h2>
      <p className="mt-2 text-encre-doux">{t("landing.signed.text")}</p>
      <div className="mt-6 flex flex-col gap-3">
        <Link
          to="/profils"
          className="inline-flex min-h-12 items-center justify-center gap-2 rounded-full bg-ciel-fonce px-6 font-bold text-white shadow-doux transition-[transform,box-shadow] duration-200 hover:-translate-y-px hover:shadow-haut"
        >
          {t("landing.signed.profiles")}
          <Icon name="arrow" size={18} className="rtl:-scale-x-100" />
        </Link>
        <Link
          to="/parent"
          className="inline-flex min-h-12 items-center justify-center gap-2 rounded-full border border-ligne bg-white px-6 font-bold transition-colors duration-200 hover:border-ciel/50"
        >
          <Icon name="lock" size={18} />
          {t("landing.nav.parent")}
        </Link>
        <Button variant="soft" onClick={logout} className="border-transparent text-encre-doux">
          <Icon name="logout" size={18} />
          {t("parent.logout")}
        </Button>
      </div>
    </Card>
  );
}

/**
 * Page d'accueil : présentation du produit, toujours accessible (bouton « Accueil » partout).
 * Ordre : description et zoom (le trajet d'une question) → fonctionnement → sécurité →
 * curiosités → adaptation → espace parent → connexion.
 */
export default function Landing() {
  const { t } = useTranslation();
  const signedIn = useAppStore((s) => s.token !== null);
  const navigate = useNavigate();
  const wasSignedIn = useRef(signedIn);
  const [mode, setMode] = useState<"login" | "register">("login");
  const steps = t("landing.how.steps", { returnObjects: true }) as {
    title: string;
    text: string;
  }[];
  const adapt = t("landing.adapt.items", { returnObjects: true }) as {
    title: string;
    text: string;
  }[];
  const parentPoints = t("landing.parents.points", { returnObjects: true }) as string[];
  const gardenPoints = t("landing.garden.points", { returnObjects: true }) as string[];
  const gardenCheer = useCheerLoop();

  // Connexion ou création de compte réussie sur cette page : direction le choix du profil.
  useEffect(() => {
    if (signedIn && !wasSignedIn.current) navigate("/profils");
    wasSignedIn.current = signedIn;
  }, [signedIn, navigate]);

  const goToAuth = (m: "login" | "register") => {
    setMode(m);
    document.getElementById("connexion")?.scrollIntoView?.({ behavior: "smooth" });
  };

  return (
    <div className="min-h-dvh">
      <LandingNav dark={false} onLogin={() => goToAuth("login")} />

      <main>
        <ZoomStory hero={<HeroContent onRegister={() => goToAuth("register")} />} />

        <div className="flex flex-col gap-24 py-24 md:gap-32 md:py-32">
          {/* Fonctionnement */}
          <Section id="how">
            <div className="grid items-center gap-12 lg:grid-cols-12">
              <div className="lg:col-span-6">
                <h2 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
                  {t("landing.how.title")}
                </h2>
                <ol className="mt-10 flex flex-col gap-7">
                  {steps.map((s, i) => (
                    <motion.li
                      key={s.title}
                      {...entreeListe(i)}
                      className="grid grid-cols-[3rem_1fr] gap-4"
                    >
                      <span className="flex h-12 w-12 items-center justify-center rounded-full border border-ligne bg-white text-xl font-extrabold shadow-doux">
                        {i + 1}
                      </span>
                      <div>
                        <h3 className="text-lg font-bold">{s.title}</h3>
                        <p className="mt-1 text-encre-doux">{s.text}</p>
                      </div>
                    </motion.li>
                  ))}
                </ol>
              </div>
              <div className="relative lg:col-span-5 lg:col-start-8">
                {/* Les trois poupées de Kotty, en grand */}
                <Garden className="relief aspect-[4/5] rounded-[2rem]">
                  <div className="absolute inset-x-0 bottom-[6%] flex justify-center">
                    <Kotty mood="wave" size={240} />
                  </div>
                </Garden>
                <motion.p
                  initial={{ opacity: 0, y: 20, scale: 0.9 }}
                  whileInView={{ opacity: 1, y: 0, scale: 1 }}
                  viewport={{ once: true }}
                  transition={{ duration: 0.7, ease: EASE_DOUX, delay: 0.2 }}
                  className="absolute start-6 top-6 max-w-60 rounded-2xl rounded-es-md border border-ligne/70 bg-white p-3 text-sm font-semibold shadow-haut"
                >
                  {t("landing.how.kotty")}
                </motion.p>
              </div>
            </div>
          </Section>

          {/* Sécurité */}
          <Section id="safety">
            <div className="relief relative overflow-hidden rounded-[2rem] bg-menthe-pale px-6 py-14 text-encre sm:px-12">
              <div className="grid gap-12 lg:grid-cols-[1fr_1.3fr]">
                <div>
                  <Icon name="shield" size={44} className="text-succes" />
                  <h2 className="mt-5 text-3xl font-extrabold tracking-tight sm:text-5xl">
                    {t("landing.safety.title")}
                  </h2>
                  <p className="mt-5 max-w-[48ch] text-lg font-semibold text-encre-doux">
                    {t("landing.safety.text")}
                  </p>
                </div>
                <ul className="flex flex-col divide-y-2 divide-encre/10">
                  {ACTIONS.map((a, i) => (
                    <motion.li
                      key={a}
                      initial={{ opacity: 0, x: 24 }}
                      whileInView={{ opacity: 1, x: 0 }}
                      viewport={{ once: true }}
                      transition={{ duration: 0.6, ease: EASE_DOUX, delay: i * 0.08 }}
                      className="flex items-start gap-4 py-4 first:pt-0 last:pb-0"
                    >
                      <span
                        className={`relief inline-flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${ACTION_STYLE[a].chip}`}
                      >
                        <Icon name={ACTION_STYLE[a].icon} size={20} />
                      </span>
                      <div>
                        <h3 className="text-lg font-bold">
                          {t(`landing.safety.actions.${a}.name`)}
                        </h3>
                        <p className="text-encre-doux">{t(`landing.safety.actions.${a}.desc`)}</p>
                      </div>
                    </motion.li>
                  ))}
                </ul>
              </div>
            </div>
          </Section>

          {/* Curiosités, en dessins */}
          <Section>
            <div className="max-w-2xl">
              <h2 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
                {t("landing.topics.title")}
              </h2>
              <p className="mt-4 text-lg text-encre-doux">{t("landing.topics.text")}</p>
            </div>
            <ul className="mx-auto mt-10 grid max-w-4xl grid-cols-2 gap-4 sm:grid-cols-3">
              {TOPICS.map((topic, i) => (
                <motion.li
                  key={topic}
                  {...entreeListe(i)}
                  className="group relief relative overflow-hidden rounded-3xl"
                >
                  <div className="aspect-[4/3]">
                    <Art
                      id={TOPIC_ART[topic]}
                      className="transition-transform duration-700 ease-(--ease-doux) group-hover:scale-105"
                    />
                  </div>
                  <p className="relief absolute start-4 bottom-4 rounded-full bg-white px-4 py-1 text-lg font-extrabold text-encre">
                    {t(`topics.${topic}`)}
                  </p>
                </motion.li>
              ))}
            </ul>
          </Section>

          {/* Le jardin de Kotty */}
          <Section>
            <div className="grid items-center gap-10 lg:grid-cols-[1.25fr_1fr]">
              <Garden className="aspect-[16/10] rounded-[2rem] shadow-haut">
                <div className="absolute inset-x-0 bottom-[7%] flex items-end justify-center gap-6 sm:gap-10">
                  <Kotty mood="play" size={140} cheer={gardenCheer} />
                </div>
              </Garden>
              <div>
                <h2 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
                  {t("landing.garden.title")}
                </h2>
                <p className="mt-5 text-lg text-encre-doux">{t("landing.garden.text")}</p>
                <ul className="mt-6 flex flex-col gap-3">
                  {gardenPoints.map((p) => (
                    <li key={p} className="flex items-center gap-3 font-semibold">
                      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-soleil-pale text-attention">
                        <Icon name="sparkle" size={16} />
                      </span>
                      {p}
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          </Section>

          {/* Adaptation */}
          <Section>
            <h2 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
              {t("landing.adapt.title")}
            </h2>
            <ul className="mt-10 grid gap-x-10 gap-y-8 sm:grid-cols-2">
              {adapt.map((item, i) => (
                <motion.li key={item.title} {...entreeListe(i)} className="flex gap-4">
                  <span className="flex h-12 w-12 shrink-0 items-center justify-center rounded-2xl bg-brume text-ciel-fonce">
                    <Icon name={ADAPT_ICONS[i] ?? "sparkle"} size={24} />
                  </span>
                  <div>
                    <h3 className="text-lg font-bold">{item.title}</h3>
                    <p className="mt-1 text-encre-doux">{item.text}</p>
                  </div>
                </motion.li>
              ))}
            </ul>
          </Section>

          {/* Espace parent */}
          <Section id="parents">
            <div className="grid items-center gap-12 md:grid-cols-2">
              <div>
                <h2 className="text-3xl font-extrabold tracking-tight sm:text-5xl">
                  {t("landing.parents.title")}
                </h2>
                <p className="mt-5 text-lg text-encre-doux">{t("landing.parents.text")}</p>
                <ul className="mt-6 flex flex-col gap-3">
                  {parentPoints.map((p) => (
                    <li key={p} className="flex items-center gap-3 font-semibold">
                      <span className="flex h-7 w-7 items-center justify-center rounded-full bg-menthe-pale text-succes">
                        <Icon name="check" size={16} />
                      </span>
                      {p}
                    </li>
                  ))}
                </ul>
                {signedIn && (
                  <Link
                    to="/parent"
                    className="mt-8 inline-flex min-h-12 items-center gap-2 rounded-full bg-encre px-6 font-bold text-white transition-transform duration-200 hover:-translate-y-px"
                  >
                    <Icon name="lock" size={18} />
                    {t("landing.nav.parent")}
                  </Link>
                )}
              </div>
              <div className="rounded-[2rem] border border-ligne/80 bg-white p-6 shadow-haut">
                <div className="flex items-center gap-3 border-b border-ligne/70 pb-4">
                  <Icon name="lock" size={22} className="text-ciel-fonce" />
                  <span className="font-extrabold">{t("parent.title")}</span>
                </div>
                <div className="mt-4 flex flex-col gap-4">
                  <Notice tone="warning" title={t("parent.alerts")} important>
                    {t("landing.parents.alertDemo")}
                  </Notice>
                  <div className="grid grid-cols-3 gap-3">
                    {(["sciences", "espace", "animaux"] as const).map((topic, i) => (
                      <div
                        key={topic}
                        className="overflow-hidden rounded-2xl border border-ligne/70"
                      >
                        <div className="h-20">
                          <Art id={TOPIC_ART[topic]} />
                        </div>
                        <p className="px-2 py-2 text-center text-sm font-bold">
                          {t(`topics.${topic}`)} · {[6, 3, 2][i]}
                        </p>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            </div>
          </Section>

          {/* Connexion */}
          <Section id="connexion">
            <div className="mx-auto grid max-w-4xl items-center gap-10 md:grid-cols-[1fr_1.15fr]">
              <div className="hidden flex-col items-center gap-5 text-center md:flex">
                <Kotty mood="play" size={140} cheer={gardenCheer} />
                <Logo height={46} />
              </div>
              {signedIn ? <SignedInCard /> : <AuthCard mode={mode} setMode={setMode} />}
            </div>
          </Section>
        </div>
      </main>

      <footer className="border-t border-ligne/70">
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-4 px-5 py-8 text-sm text-encre-doux">
          <Logo height={30} />
          <p>{t("landing.footer")}</p>
        </div>
      </footer>
    </div>
  );
}
