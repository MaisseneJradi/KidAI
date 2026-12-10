import {
  AnimatePresence,
  motion,
  useMotionValueEvent,
  useReducedMotion,
  useScroll,
  useTransform,
  type MotionValue,
} from "framer-motion";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { useTranslation } from "react-i18next";
import { EASE_DOUX, RESSORT, RESSORT_KOTTY } from "../../lib/motion";
import { Icon } from "../Icon";
import { Kotty } from "../Kotty";
type Scene = "jardin" | "fleurs" | "pont" | "livres";

/**
 * Illustrations originales du jardin (générées pour KidAI) : la vue d'ensemble puis trois
 * gros plans. Chaque couche a ses images-clés [progression, opacité, échelle] : la caméra
 * avance dans le jardin et chaque gros plan prend le relais en fondu, jamais une coupe.
 */
const LAYERS: { id: Scene; origin: string; keys: number[]; opacity: number[]; scale: number[] }[] =
  [
    {
      id: "jardin",
      origin: "28% 82%",
      keys: [0, 0.04, 0.13, 0.17],
      opacity: [1, 1, 1, 0],
      scale: [1, 1, 1.7, 2],
    },
    {
      id: "fleurs",
      origin: "50% 55%",
      keys: [0.13, 0.17, 0.32, 0.38],
      opacity: [0, 1, 1, 0],
      scale: [1.25, 1.05, 1, 1.35],
    },
    {
      id: "pont",
      origin: "50% 45%",
      keys: [0.32, 0.38, 0.62, 0.68],
      opacity: [0, 1, 1, 0],
      scale: [1.25, 1.05, 1, 1.35],
    },
    {
      id: "livres",
      origin: "62% 45%",
      keys: [0.62, 0.68, 1],
      opacity: [0, 1, 1],
      scale: [1.25, 1.05, 1],
    },
  ];

const src = (id: Scene, w = 1536) => `/jardin/${id}-${w}.webp`;
const srcSet = (id: Scene) => `${src(id, 768)} 768w, ${src(id, 1536)} 1536w`;

function Layer({ index, progress }: { index: number; progress: MotionValue<number> }) {
  const l = LAYERS[index]!;
  const opacity = useTransform(progress, l.keys, l.opacity);
  const scale = useTransform(progress, l.keys, l.scale);
  return (
    <motion.img
      src={src(l.id)}
      srcSet={srcSet(l.id)}
      sizes="100vw"
      alt=""
      aria-hidden="true"
      decoding="async"
      loading={index === 0 ? "eager" : "lazy"}
      data-scene={l.id}
      style={{ opacity, scale, transformOrigin: l.origin }}
      className="absolute inset-0 h-full w-full object-cover will-change-transform"
    />
  );
}

function AnswerCard() {
  const { t } = useTranslation();
  return (
    <div className="flex flex-col gap-3">
      <p className="relief self-end rounded-2xl rounded-se-md bg-rose px-4 py-2.5 font-bold text-encre">
        {t("landing.story.question")}
      </p>
      <div className="flex items-end gap-2">
        <motion.div layoutId="landing-kotty" transition={RESSORT_KOTTY} className="shrink-0">
          <Kotty mood="wonder" size={100} sitting />
        </motion.div>
        <div className="relief rounded-2xl rounded-ss-md bg-white p-4 text-encre">
          <p>{t("landing.story.answer")}</p>
          <p className="mt-2 inline-flex items-center gap-1.5 rounded-full bg-brume px-2.5 py-1 text-xs font-bold text-ciel-fonce">
            <Icon name="book" size={14} />
            {t("landing.story.source")}
          </p>
        </div>
      </div>
    </div>
  );
}

/**
 * Premier écran et grand moment de la page, en une seule scène : le jardin de Kotty.
 * Au défilement, la caméra s'approche des fleurs (la question naît), du pont des lanternes
 * (le contrôle de sécurité) puis de l'arbre-bibliothèque (la leçon), et les poupées, qui jouaient
 * dans la prairie, viennent s'asseoir à côté de la réponse.
 * Mouvement réduit : le jardin fixe et les trois chapitres empilés.
 */
export function ZoomStory({ hero }: { hero: ReactNode }) {
  const reduce = useReducedMotion();
  return reduce ? <StoryStill hero={hero} /> : <StoryLive hero={hero} />;
}

function StoryLive({ hero }: { hero: ReactNode }) {
  const { t } = useTranslation();
  const section = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: section, offset: ["start start", "end end"] });
  const chapters = t("landing.story.chapters", { returnObjects: true }) as {
    title: string;
    text: string;
  }[];
  const [chapter, setChapter] = useState(-1);
  const [answered, setAnswered] = useState(false);
  const heroRef = useRef<HTMLDivElement>(null);

  // Le premier écran effacé ne doit plus recevoir le focus clavier.
  useEffect(() => {
    heroRef.current?.toggleAttribute("inert", chapter >= 0);
  }, [chapter]);

  useMotionValueEvent(scrollYProgress, "change", (p) => {
    setChapter(p < 0.1 ? -1 : p < 0.36 ? 0 : p < 0.66 ? 1 : 2);
    setAnswered(p > 0.8);
  });

  const heroOpacity = useTransform(scrollYProgress, [0.02, 0.09], [1, 0]);
  const heroY = useTransform(scrollYProgress, [0.02, 0.09], [0, -60]);
  const bar = useTransform(scrollYProgress, [0.1, 0.95], [0, 1]);

  return (
    <section ref={section} aria-labelledby="hero-title" className="relative h-[420vh] bg-[#BFE3F5]">
      <div className="sticky top-0 h-svh min-h-[36rem] overflow-hidden text-encre">
        {LAYERS.map((_, i) => (
          <Layer key={i} index={i} progress={scrollYProgress} />
        ))}

        {/* Le premier écran : il s'efface quand la caméra avance */}
        <motion.div
          style={{ opacity: heroOpacity, y: heroY }}
          ref={heroRef}
          className="absolute inset-0 flex flex-col"
        >
          {hero}
        </motion.div>

        {/* Les poupées jouent dans la prairie, puis rejoignent leur réponse */}
        {!answered && chapter < 0 && (
          <motion.div
            style={{ opacity: heroOpacity }}
            className="pointer-events-none absolute end-[max(1.25rem,calc((100vw-80rem)/2+1.25rem))] bottom-[max(9rem,20vh)] hidden md:block"
          >
            <motion.div layoutId="landing-kotty" transition={RESSORT_KOTTY}>
              <Kotty mood="play" size={220} cheer className="max-w-[38vw]" />
            </motion.div>
          </motion.div>
        )}

        {/* Mimosa, la jardinière (4ᵉ peluche originale), traverse le massif de fleurs */}
        <AnimatePresence>
          {chapter === 0 && (
            <motion.div
              key="mimosa"
              aria-hidden="true"
              initial={{ x: "45vw", opacity: 0 }}
              animate={{ x: 0, opacity: 1 }}
              exit={{ x: "-20vw", opacity: 0 }}
              transition={{ duration: 2.4, ease: EASE_DOUX }}
              className="pointer-events-none absolute end-[6%] bottom-[14%] h-[min(42vh,22rem)]"
            >
              <motion.img
                src="/kotty/mimosa.webp"
                alt=""
                draggable={false}
                animate={{ y: [0, -10, 0], rotate: [-2, 2, -2] }}
                transition={{ duration: 0.8, repeat: Infinity, ease: "easeInOut" }}
                className="h-full w-auto drop-shadow-[0_10px_14px_rgb(31_42_60/0.25)]"
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Nilo, le gardien du pont (6ᵉ peluche originale), debout sur la grosse pierre à
            droite du ruisseau, vérifie la question avec sa lanterne */}
        <AnimatePresence>
          {chapter === 1 && (
            <motion.div
              key="nilo"
              aria-hidden="true"
              initial={{ y: -40, scale: 0.7, opacity: 0 }}
              animate={{ y: 0, scale: 1, opacity: 1 }}
              exit={{ y: -20, opacity: 0 }}
              transition={RESSORT}
              style={{ transformOrigin: "50% 100%" }}
              className="pointer-events-none absolute start-[70%] bottom-[27%] h-[min(32vh,17rem)] max-md:hidden"
            >
              <motion.img
                src="/kotty/nilo.webp"
                alt=""
                draggable={false}
                animate={{ rotate: [-2, 2, -2], y: [0, -6, 0] }}
                transition={{ duration: 1.8, repeat: Infinity, ease: "easeInOut" }}
                style={{ transformOrigin: "50% 100%" }}
                className="h-full w-auto drop-shadow-[0_10px_14px_rgb(31_42_60/0.25)]"
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Tilia, la lectrice (5ᵉ peluche originale), assise devant l'arbre-bibliothèque */}
        <AnimatePresence>
          {chapter === 2 && (
            <motion.div
              key="tilia"
              aria-hidden="true"
              initial={{ y: 60, scale: 0.6, opacity: 0 }}
              animate={{ y: 0, scale: 1, opacity: 1 }}
              exit={{ y: 40, opacity: 0 }}
              transition={RESSORT}
              style={{ transformOrigin: "50% 100%" }}
              className="pointer-events-none absolute start-[46%] bottom-[10%] h-[min(40vh,21rem)] max-md:hidden"
            >
              <motion.img
                src="/kotty/tilia.webp"
                alt=""
                draggable={false}
                animate={{ rotate: [-3, 3, -3], y: [0, -4, 0] }}
                transition={{ duration: 2.6, repeat: Infinity, ease: "easeInOut" }}
                style={{ transformOrigin: "50% 100%" }}
                className="h-full w-auto drop-shadow-[0_10px_14px_rgb(31_42_60/0.25)]"
              />
            </motion.div>
          )}
        </AnimatePresence>

        {/* Les chapitres, dans des bulles de bande dessinée */}
        <div className="absolute inset-x-0 bottom-0 mx-auto grid max-w-6xl items-end gap-6 px-5 pb-8 md:grid-cols-2">
          <AnimatePresence mode="wait">
            {chapter >= 0 && (
              <motion.div
                key={chapter}
                initial={{ opacity: 0, y: 30, scale: 0.9, rotate: -2 }}
                animate={{ opacity: 1, y: 0, scale: 1, rotate: 0 }}
                exit={{ opacity: 0, y: -16, scale: 0.95 }}
                transition={RESSORT}
                className="relief max-w-md rounded-3xl bg-white p-5"
              >
                <p className="flex items-center gap-3 font-extrabold text-ciel-fonce">
                  <span className="relief flex h-10 w-10 items-center justify-center rounded-full bg-soleil text-lg text-encre">
                    {chapter + 1}
                  </span>
                  {t("landing.story.title")}
                </p>
                <h2 className="font-display mt-3 text-3xl font-bold sm:text-4xl">
                  {chapters[chapter]?.title}
                </h2>
                <p className="mt-2 text-lg font-semibold text-encre-doux">
                  {chapters[chapter]?.text}
                </p>
              </motion.div>
            )}
          </AnimatePresence>
          <div className="md:justify-self-end">
            <AnimatePresence>
              {answered && (
                <motion.div
                  initial={{ opacity: 0, y: 30, scale: 0.9 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, y: 20 }}
                  transition={RESSORT}
                  className="w-full max-w-md"
                >
                  <AnswerCard />
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          {chapter >= 0 && (
            <div
              className="relief h-3 overflow-hidden rounded-full bg-white md:col-span-2"
              aria-hidden="true"
            >
              <motion.span
                style={{ scaleX: bar }}
                className="block h-full origin-left bg-soleil rtl:origin-right"
              />
            </div>
          )}
        </div>
      </div>
    </section>
  );
}

const CHAPTER_SCENES: Scene[] = ["fleurs", "pont", "livres"];

function StoryStill({ hero }: { hero: ReactNode }) {
  const { t } = useTranslation();
  const chapters = t("landing.story.chapters", { returnObjects: true }) as {
    title: string;
    text: string;
  }[];
  return (
    <>
      <section
        aria-labelledby="hero-title"
        className="relative flex min-h-svh flex-col overflow-hidden text-encre"
      >
        <img
          src={src("jardin")}
          srcSet={srcSet("jardin")}
          sizes="100vw"
          alt=""
          aria-hidden="true"
          className="absolute inset-0 -z-10 h-full w-full object-cover"
        />
        {hero}
      </section>
      <section className="mx-auto grid w-full max-w-6xl gap-8 px-5 py-16 md:grid-cols-3">
        {chapters.map((c, i) => (
          <div key={c.title}>
            <img
              src={src(CHAPTER_SCENES[i]!, 768)}
              alt=""
              aria-hidden="true"
              className="relief aspect-[16/9] w-full rounded-3xl object-cover"
            />
            <h2 className="font-display mt-4 text-2xl font-bold">{c.title}</h2>
            <p className="mt-1 text-encre-doux">{c.text}</p>
          </div>
        ))}
        <div className="md:col-span-3 md:max-w-md">
          <AnswerCard />
        </div>
      </section>
    </>
  );
}
