import type { Topic } from "../api/types";

/** Les dessins animés de KidAI (composant Art). */
export type ArtId =
  | "sciences"
  | "espace"
  | "animaux"
  | "histoire"
  | "corps"
  | "livres"
  | "ciel"
  | "volcan"
  | "etoile";

export const TOPIC_ART: Record<Topic, ArtId> = {
  sciences: "sciences",
  espace: "espace",
  animaux: "animaux",
  histoire: "histoire",
  corps: "corps",
  autre: "livres",
};
