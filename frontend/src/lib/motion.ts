import type { Transition } from "framer-motion";

/**
 * Un seul langage de mouvement pour toute l'application : mêmes ressorts, même courbe.
 * Les écrans, les bulles, les listes et Kotty bougent tous « de la même façon ».
 */

/** Courbe de sortie exponentielle (même valeur que --ease-doux en CSS). */
export const EASE_DOUX = [0.16, 1, 0.3, 1] as const;

/** Ressort doux : apparitions, changements de taille, déplacements. */
export const RESSORT: Transition = { type: "spring", stiffness: 260, damping: 26, mass: 0.9 };

/** Ressort lent : le grand déplacement de Kotty (de la scène à sa place assise). */
export const RESSORT_KOTTY: Transition = { type: "spring", stiffness: 140, damping: 20, mass: 1 };

/** Entrée d'un écran ou d'un bloc : déjà presque visible, glisse de 8 px. */
export const entree = {
  initial: { opacity: 0, y: 8 },
  animate: { opacity: 1, y: 0 },
  transition: { duration: 0.35, ease: EASE_DOUX },
};

/** Délai entre les éléments d'une liste (cartes de profils, suggestions). */
export const DECALAGE = 0.06;

export const entreeListe = (i: number) => ({
  initial: { opacity: 0, y: 10 },
  animate: { opacity: 1, y: 0 },
  transition: { ...RESSORT, delay: i * DECALAGE },
});
