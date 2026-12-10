import { motion } from "framer-motion";
import { useTranslation } from "react-i18next";
import { useHistory } from "../api/hooks";
import { TOPICS, type HistoryItem, type Topic } from "../api/types";
import { Kotty } from "../components/Kotty";
import { Art } from "../components/Art";
import { TOPIC_ART } from "../lib/art";
import { entreeListe } from "../lib/motion";
import { useAppStore } from "../store/useAppStore";

export default function Decouvertes() {
  const { t } = useTranslation();
  const childId = useAppStore((s) => s.currentChildId);
  const { data: history, isLoading } = useHistory(childId);

  const byTopic = new Map<Topic, HistoryItem[]>();
  for (const item of history ?? []) {
    byTopic.set(item.topic, [...(byTopic.get(item.topic) ?? []), item]);
  }

  return (
    <div className="flex flex-col gap-8">
      <h1 className="text-3xl font-extrabold tracking-tight">{t("discoveries.title")}</h1>
      {isLoading && <p className="text-encre-doux">{t("common.loading")}</p>}
      {history?.length === 0 && (
        <div className="flex flex-col items-center gap-3 text-center">
          <Kotty mood="play" size={120} />
          <p className="max-w-sm text-encre-doux">{t("discoveries.empty")}</p>
        </div>
      )}
      {TOPICS.filter((topic) => byTopic.has(topic)).map((topic, s) => (
        <motion.section key={topic} {...entreeListe(s)} aria-labelledby={`topic-${topic}`}>
          <div className="relief relative h-28 overflow-hidden rounded-[var(--radius-carte)]">
            <Art id={TOPIC_ART[topic]} />
            <h2
              id={`topic-${topic}`}
              className="relief absolute start-4 bottom-3 flex items-baseline gap-2 rounded-full bg-white px-4 py-1 text-xl font-bold text-encre"
            >
              {t(`topics.${topic}`)}
              <span className="text-base font-bold text-encre-doux tabular-nums">
                {byTopic.get(topic)!.length}
              </span>
            </h2>
          </div>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2">
            {byTopic.get(topic)!.map((item) => (
              <li
                key={item.message_id}
                className="h-full border border-ligne/70 bg-white p-4 shadow-doux"
                style={{ borderRadius: "var(--radius-carte)" }}
              >
                <p className="font-bold" dir="auto">
                  {item.question}
                </p>
                <p className="mt-2 line-clamp-3 text-sm text-encre-doux" dir="auto">
                  {item.answer}
                </p>
              </li>
            ))}
          </ul>
        </motion.section>
      ))}
    </div>
  );
}
