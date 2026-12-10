import { motion } from "framer-motion";
import { useEffect, useRef, useState, type FormEvent } from "react";
import { useTranslation } from "react-i18next";
import { ApiError } from "../api/client";
import { useChildren, useImage, useSendMessage, useSimplify } from "../api/hooks";
import { ANSWER_ACTIONS, type MessageResponse } from "../api/types";
import { Bubble } from "../components/Bubble";
import { Button } from "../components/Button";
import { Icon } from "../components/Icon";
import { Kotty, type KottyMood } from "../components/Kotty";
import { Notice } from "../components/Notice";
import { Garden } from "../components/Garden";
import { useCheerLoop } from "../lib/useCheerLoop";
import { Art } from "../components/Art";
import type { ArtId } from "../lib/art";
import { entreeListe, RESSORT_KOTTY } from "../lib/motion";
import { playPop } from "../lib/sound";
import { useAppStore } from "../store/useAppStore";

interface Exchange {
  question: string;
  response: MessageResponse;
}

/** Dernière demande envoyée, pour « Réessayer » après une erreur. */
type LastRequest = { kind: "ask"; question: string } | { kind: "simplify"; exchange: Exchange };

/** Dessin de chaque idée de question (même ordre dans fr.json et ar.json) : ciel, volcan, renard, cœur. */
const SUGGESTION_ART: ArtId[] = ["ciel", "volcan", "animaux", "corps"];

function moodFor(pending: boolean, last?: MessageResponse): KottyMood {
  if (pending) return "think";
  if (!last) return "wave";
  // Étape 5 : réaction de Kotty selon l'action (douceur pour les sujets délicats).
  return last.action === "ALLOW" || last.action === "REDIRECT" ? "wonder" : "reassure";
}

function Illustration({ childId, messageId }: { childId: string; messageId: string }) {
  const { t } = useTranslation();
  const { data } = useImage(childId, messageId, true);
  if (!data || data.status === "pending") {
    return (
      <p className="mt-3 flex items-center gap-2 text-sm text-encre-doux" role="status">
        <Icon name="palette" size={18} />
        {t("chat.imageLoading")}
      </p>
    );
  }
  if (data.status !== "ready" || !data.url) return null;
  return (
    <motion.img
      initial={{ opacity: 0, scale: 0.94 }}
      animate={{ opacity: 1, scale: 1 }}
      src={data.url}
      alt={t("chat.imageAlt")}
      className="mt-3 w-full max-w-xs rounded-2xl"
    />
  );
}

function ThinkingBubble() {
  const { t } = useTranslation();
  return (
    <Bubble from="kotty">
      <span role="status" className="flex items-center gap-2 text-encre-doux">
        {t("chat.thinking")}
        <span aria-hidden="true" className="flex gap-1">
          {[0, 1, 2].map((i) => (
            <motion.span
              key={i}
              className="h-2 w-2 rounded-full bg-ciel"
              animate={{ y: [0, -5, 0] }}
              transition={{ duration: 0.6, repeat: Infinity, delay: i * 0.15 }}
            />
          ))}
        </span>
      </span>
    </Bubble>
  );
}

export default function Chat() {
  const { t } = useTranslation();
  const childId = useAppStore((s) => s.currentChildId)!;
  const lang = useAppStore((s) => s.lang);
  const sounds = useAppStore((s) => s.sounds);
  const child = useChildren().data?.find((c) => c.id === childId);
  const send = useSendMessage(childId);
  const simplify = useSimplify(childId);
  const [question, setQuestion] = useState("");
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  /** Question envoyée dont la réponse n'est pas encore arrivée (ou a échoué) : affichée tout de suite. */
  const [waiting, setWaiting] = useState<string | null>(null);
  const [lastRequest, setLastRequest] = useState<LastRequest | null>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const stageCheer = useCheerLoop();
  /** Les poupées fêtent chaque nouvelle réponse (2 s) en criant « Kotty ! ». */
  const [celebrate, setCelebrate] = useState(false);

  const pending = send.isPending || simplify.isPending;
  const failure = send.error ?? simplify.error;
  // 503 : le modèle (Ollama) est indisponible côté serveur, ce n'est pas la faute de l'enfant.
  const errorKey =
    failure instanceof ApiError && failure.status === 503 ? "chat.unavailable" : "chat.error";
  const last = exchanges.at(-1)?.response;
  const suggestions = t("chat.suggestions", { returnObjects: true }) as string[];
  /** Avant la première question, Kotty joue en grand sur la scène ; ensuite il s'assoit, petit. */
  const onStage = exchanges.length === 0 && !waiting && !failure;

  useEffect(() => {
    if (!celebrate) return;
    const done = setTimeout(() => setCelebrate(false), 2200);
    return () => clearTimeout(done);
  }, [celebrate, exchanges.length]);

  useEffect(() => {
    if (!onStage) endRef.current?.scrollIntoView?.({ behavior: "smooth", block: "end" });
  }, [exchanges.length, pending, waiting, onStage]);

  const addExchange = (exchange: Exchange) => {
    setWaiting(null);
    setExchanges((prev) => [...prev, exchange]);
    if (sounds) playPop();
    if (ANSWER_ACTIONS.includes(exchange.response.action)) setCelebrate(true);
  };

  const ask = (text: string) => {
    const q = text.trim();
    if (!q || pending) return;
    setQuestion("");
    setWaiting(q);
    setLastRequest({ kind: "ask", question: q });
    // Une nouvelle demande efface l'erreur de la précédente, quel que soit son type.
    simplify.reset();
    send.mutate(
      { question: q, lang },
      { onSuccess: (response) => addExchange({ question: q, response }) },
    );
  };

  const onSubmit = (e: FormEvent) => {
    e.preventDefault();
    ask(question);
  };

  const askSimpler = (ex: Exchange) => {
    setWaiting(t("chat.simpler"));
    setLastRequest({ kind: "simplify", exchange: ex });
    send.reset();
    simplify.mutate(ex.response.message_id, {
      onSuccess: (response) => addExchange({ question: t("chat.simpler"), response }),
    });
  };

  const retry = () => {
    if (!lastRequest || pending) return;
    if (lastRequest.kind === "ask") ask(lastRequest.question);
    else askSimpler(lastRequest.exchange);
  };

  return (
    <div className="flex flex-1 flex-col gap-4">
      {onStage && (
        <Garden className="aspect-[16/8] rounded-[var(--radius-carte)] border border-ligne/70 shadow-doux sm:aspect-[16/7]">
          <div className="absolute inset-x-0 bottom-[5%] flex items-end justify-center gap-6 sm:gap-10">
            <motion.div
              layoutId="kotty"
              transition={RESSORT_KOTTY}
              initial={{ scale: 0.6, opacity: 0 }}
              animate={{ scale: 1, opacity: 1 }}
            >
              <Kotty mood="play" size={130} cheer={stageCheer} />
            </motion.div>
          </div>
        </Garden>
      )}

      <div className="flex flex-col gap-3" aria-live="polite">
        <Bubble from="kotty">{t("chat.greeting", { name: child?.first_name ?? "" })}</Bubble>

        {exchanges.map((ex, i) => {
          const answered = ANSWER_ACTIONS.includes(ex.response.action);
          const src = ex.response.rag_source;
          return (
            <div key={`${ex.response.message_id}-${i}`} className="flex flex-col gap-3">
              <Bubble from="child">
                <p dir="auto">{ex.question}</p>
              </Bubble>
              <Bubble from={answered ? "kotty" : "gentle"}>
                {/* La réponse peut être en arabe sur un appareil en français : sens propre. */}
                <p lang={ex.response.lang} dir={ex.response.lang === "ar" ? "rtl" : "ltr"}>
                  {ex.response.text}
                </p>
                {!answered &&
                  (ex.response.action === "BLOCK" ? (
                    <Notice tone="info" icon="sparkle" className="mt-3 text-sm font-semibold">
                      {t("chat.blockHint")}
                    </Notice>
                  ) : (
                    <Notice tone="care" important className="mt-3 text-sm font-semibold">
                      {t("chat.gentleHint")}
                    </Notice>
                  ))}
                {src && (
                  <p className="mt-3 inline-flex items-center gap-1.5 rounded-full bg-brume px-3 py-1 text-sm font-semibold text-ciel-fonce">
                    {/* Sans titre de leçon vérifié, on cite le manuel et la page (étape 6). */}
                    <Icon name="book" size={16} />
                    {src.chapter
                      ? t("chat.source", { book: src.book, chapter: src.chapter })
                      : t("chat.sourceBook", { book: src.book, page: src.page })}
                  </p>
                )}
                {ex.response.image_status !== "none" && (
                  <Illustration childId={childId} messageId={ex.response.message_id} />
                )}
                {answered && i === exchanges.length - 1 && (
                  <div>
                    <Button
                      variant="soft"
                      className="mt-3 min-h-11 text-sm"
                      disabled={pending}
                      onClick={() => askSimpler(ex)}
                    >
                      <Icon name="bulb" size={18} className="text-soleil" />
                      {t("chat.simpler")}
                    </Button>
                  </div>
                )}
              </Bubble>
            </div>
          );
        })}

        {waiting && (
          <Bubble from="child">
            <p dir="auto">{waiting}</p>
          </Bubble>
        )}
        {pending && <ThinkingBubble />}
        {failure && (
          <Notice
            tone="warning"
            role="alert"
            important
            className="max-w-[85%] self-start"
            action={
              lastRequest && (
                <Button variant="soft" className="min-h-10 px-4 text-sm" onClick={retry}>
                  <Icon name="refresh" size={16} />
                  {t("chat.retry")}
                </Button>
              )
            }
          >
            {t(errorKey)}
          </Notice>
        )}
        <div ref={endRef} />
      </div>

      {exchanges.length === 0 && (
        <section aria-labelledby="suggestions-title" className="mt-1">
          <h2 id="suggestions-title" className="mb-3 font-bold text-encre-doux">
            {t("chat.suggestionsTitle")}
          </h2>
          <ul className="grid grid-cols-2 gap-3">
            {suggestions.map((s, i) => (
              <motion.li key={s} {...entreeListe(i)}>
                <button
                  type="button"
                  onClick={() => ask(s)}
                  disabled={pending}
                  className="group relief-btn flex h-full w-full flex-col overflow-hidden rounded-2xl bg-white text-start disabled:opacity-50"
                >
                  <span className="block h-16 overflow-hidden sm:h-20">
                    <Art
                      id={SUGGESTION_ART[i] ?? "livres"}
                      className="transition-transform duration-500 ease-(--ease-doux) group-hover:scale-105"
                    />
                  </span>
                  <span className="p-3 text-sm font-bold sm:text-base">{s}</span>
                </button>
              </motion.li>
            ))}
          </ul>
        </section>
      )}

      <form
        onSubmit={onSubmit}
        className="sticky bottom-28 mt-auto flex items-center gap-2 rounded-full border border-ligne/80 bg-white p-2 shadow-haut md:bottom-4"
      >
        {/* Kotty s'assoit sur la barre une fois la conversation lancée. */}
        {!onStage && (
          <motion.div
            layoutId="kotty"
            transition={RESSORT_KOTTY}
            className="-mt-9 -mb-1 shrink-0 self-end"
          >
            <Kotty mood={moodFor(pending, last)} size={64} sitting cheer={celebrate} />
          </motion.div>
        )}
        <label htmlFor="question" className="sr-only">
          {t("chat.inputLabel")}
        </label>
        <input
          id="question"
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          placeholder={t("chat.placeholder")}
          autoComplete="off"
          maxLength={500}
          className="min-h-12 min-w-0 flex-1 rounded-full bg-papier px-4 text-encre placeholder:text-encre-doux/80 focus:bg-white focus:outline-none focus-visible:ring-2 focus-visible:ring-ciel-fonce"
        />
        <Button
          type="submit"
          className="shrink-0 px-4 sm:px-5"
          disabled={!question.trim() || pending}
        >
          <Icon name="send" size={18} className="rtl:-scale-x-100" />
          <span>{t("chat.send")}</span>
        </Button>
      </form>
    </div>
  );
}
