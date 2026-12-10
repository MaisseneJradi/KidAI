import "@testing-library/jest-dom/vitest";
import { cleanup } from "@testing-library/react";
import { MotionGlobalConfig } from "framer-motion";
import { setupServer } from "msw/node";
import { afterAll, afterEach, beforeAll, beforeEach } from "vitest";
import { applyLanguage } from "../src/i18n";
import { handlers, resetMockDb } from "../src/mocks/handlers";
import { useAppStore } from "../src/store/useAppStore";

export const server = setupServer(...handlers);

// Les animations en boucle (poupées de Kotty, lanternes) tourneraient sans fin dans jsdom :
// on les saute, l'état final s'applique tout de suite.
MotionGlobalConfig.skipAnimations = true;

// jsdom n'a pas IntersectionObserver (apparitions au défilement de la page d'accueil) : tout est « visible ».
class FakeIntersectionObserver {
  constructor(private readonly callback: IntersectionObserverCallback) {}
  observe(target: Element) {
    this.callback(
      [{ isIntersecting: true, target, intersectionRatio: 1 } as IntersectionObserverEntry],
      this as unknown as IntersectionObserver,
    );
  }
  unobserve() {}
  disconnect() {}
  takeRecords() {
    return [];
  }
}
globalThis.IntersectionObserver ??=
  FakeIntersectionObserver as unknown as typeof IntersectionObserver;

beforeAll(() => server.listen({ onUnhandledRequest: "error" }));
beforeEach(() => {
  resetMockDb();
  localStorage.clear();
  useAppStore.setState({
    token: "test-token",
    currentChildId: null,
    lang: "fr",
    sounds: false,
    theme: "auto",
    parentUnlocked: false,
  });
  applyLanguage("fr");
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
});
afterAll(() => server.close());
