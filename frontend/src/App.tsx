import { MotionConfig } from "framer-motion";
import { useEffect, type ReactElement } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useChildren } from "./api/hooks";
import { ChildLayout } from "./components/ChildLayout";
import { applyLanguage } from "./i18n";
import { bandForAge } from "./lib/ageBand";
import Accueil from "./pages/Accueil";
import Badges from "./pages/Badges";
import Chat from "./pages/Chat";
import Decouvertes from "./pages/Decouvertes";
import Landing from "./pages/Landing";
import Parent from "./pages/Parent";
import Reglages from "./pages/Reglages";
import { useAppStore } from "./store/useAppStore";

/** Applique la langue (et le RTL), le thème d'âge et les besoins d'adaptation à toute la page. */
function useGlobalAppearance() {
  const lang = useAppStore((s) => s.lang);
  const theme = useAppStore((s) => s.theme);
  const childId = useAppStore((s) => s.currentChildId);
  const child = useChildren().data?.find((c) => c.id === childId);
  const age = child?.age;
  const needs = child?.needs.join(" ") ?? "";

  useEffect(() => applyLanguage(lang), [lang]);

  useEffect(() => {
    const band = theme !== "auto" ? theme : age !== undefined ? bandForAge(age) : "middle";
    document.documentElement.dataset.band = band;
  }, [theme, age]);

  useEffect(() => {
    document.documentElement.dataset.needs = needs;
  }, [needs]);
}

/** Pages réservées au parent connecté : sinon, retour à la page d'accueil (et à sa connexion). */
function Protected({ children }: { children: ReactElement }) {
  const token = useAppStore((s) => s.token);
  return token ? children : <Navigate to="/" replace />;
}

export default function App() {
  useGlobalAppearance();
  // Un seul réglage de mouvement pour toute l'app : respecte « réduire les animations » du système.
  return (
    <MotionConfig reducedMotion="user">
      <Routes>
        {/* La présentation du produit : toujours accessible (bouton « Accueil » partout). */}
        <Route path="/" element={<Landing />} />
        <Route
          path="/profils"
          element={
            <Protected>
              <Accueil />
            </Protected>
          }
        />
        <Route
          path="/parent"
          element={
            <Protected>
              <Parent />
            </Protected>
          }
        />
        <Route
          element={
            <Protected>
              <ChildLayout />
            </Protected>
          }
        >
          <Route path="/chat" element={<Chat />} />
          <Route path="/decouvertes" element={<Decouvertes />} />
          <Route path="/badges" element={<Badges />} />
          <Route path="/reglages" element={<Reglages />} />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes>
    </MotionConfig>
  );
}
