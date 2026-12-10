import { screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { http, HttpResponse } from "msw";
import { describe, expect, it } from "vitest";
import type { MessageResponse } from "../src/api/types";
import { useAppStore } from "../src/store/useAppStore";
import { server } from "./setup";
import { renderApp } from "./utils";

describe("page d'accueil (présentation du produit)", () => {
  it("présente le produit dans l'ordre, puis la connexion", () => {
    useAppStore.setState({ token: null });
    renderApp("/");
    const headings = screen.getAllByRole("heading").map((h) => h.textContent);
    const order = [
      "Les grandes questions des enfants méritent des réponses sûres.",
      "Comment ça marche",
      "Une réaction juste pour chaque question",
      "L'espace parent, protégé par un code",
      "Bienvenue sur KidAI",
    ].map((title) => headings.indexOf(title));
    expect(order.every((i) => i >= 0)).toBe(true);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
  });

  it("est entièrement dessinée : un jardin de dessin animé, sans photo", () => {
    useAppStore.setState({ token: null });
    renderApp("/");
    expect(document.querySelector('[data-art="sciences"]')).not.toBeNull();
    expect(document.querySelector("img[src*='/img/']")).toBeNull();
    expect(screen.queryByRole("link", { name: "Crédits photos" })).toBeNull();
  });

  it("reste accessible une fois connecté, avec un accès aux profils et à l'espace parent", async () => {
    const user = userEvent.setup();
    renderApp("/");
    expect(screen.queryByRole("heading", { name: "Bienvenue sur KidAI" })).toBeNull();
    expect(screen.getByRole("heading", { name: "Vous êtes connecté" })).toBeInTheDocument();

    await user.click(screen.getAllByRole("link", { name: /Commencer/ })[0]);
    expect(await screen.findByRole("heading", { name: "Qui es-tu ?" })).toBeInTheDocument();
  });

  it("renvoie à l'accueil une page réservée quand le parent n'est pas connecté", () => {
    useAppStore.setState({ token: null });
    renderApp("/parent");
    expect(screen.getByRole("heading", { name: "Bienvenue sur KidAI" })).toBeInTheDocument();
  });
});

describe("bouton Accueil", () => {
  it("ramène à la présentation depuis le chat", async () => {
    const user = userEvent.setup();
    renderApp("/profils");
    await user.click(await screen.findByRole("button", { name: /Yasmine/ }));
    await screen.findByText(/Bonjour Yasmine/);

    await user.click(screen.getAllByRole("link", { name: "Accueil" })[0]);
    expect(
      await screen.findByRole("heading", {
        name: "Les grandes questions des enfants méritent des réponses sûres.",
      }),
    ).toBeInTheDocument();
  });

  it("ramène à la présentation depuis l'espace parent", async () => {
    const user = userEvent.setup();
    renderApp("/parent");
    await user.click(screen.getByRole("link", { name: /Accueil/ }));
    expect(await screen.findByRole("heading", { name: "Comment ça marche" })).toBeInTheDocument();
  });
});

describe("Kotty dans le chat", () => {
  it("joue en grand avant la première question, puis s'assoit, petit", async () => {
    server.use(
      http.post("/api/chat/:childId/messages", () => {
        const res: MessageResponse = {
          message_id: "m1",
          text: "Le ciel est bleu car l'air disperse la lumière bleue.",
          action: "ALLOW",
          lang: "fr",
          rag_source: null,
          image_status: "none",
          safety: { input_risk: "safe", output_check: "pass" },
        };
        return HttpResponse.json(res);
      }),
    );
    const user = userEvent.setup();
    renderApp("/profils");
    await user.click(await screen.findByRole("button", { name: /Yasmine/ }));

    const playing = await screen.findByRole("img", { name: /Kotty/ });
    expect(playing).toHaveAttribute("data-mood", "play");
    expect(playing).not.toHaveAttribute("data-sitting");

    await user.click(screen.getByRole("button", { name: /Pourquoi le ciel est bleu/ }));
    await screen.findByText(/disperse la lumière bleue/);
    // Les poupées, assises, fêtent la réponse en criant « Kotty ! ».
    const seated = screen.getByRole("img", { name: /Kotty/ });
    expect(seated).toHaveAttribute("data-cheer", "true");
    expect(seated).toHaveAttribute("data-sitting", "true");
    expect(seated).toHaveAttribute("data-mood", "wonder");
  });

  it("une erreur s'affiche en alerte avec un bouton Réessayer qui renvoie la question", async () => {
    let calls = 0;
    server.use(
      http.post("/api/chat/:childId/messages", () => {
        calls += 1;
        if (calls === 1) return new HttpResponse(null, { status: 500 });
        const res: MessageResponse = {
          message_id: "m2",
          text: "La mer est salée grâce aux minéraux des roches.",
          action: "ALLOW",
          lang: "fr",
          rag_source: null,
          image_status: "none",
          safety: { input_risk: "safe", output_check: "pass" },
        };
        return HttpResponse.json(res);
      }),
    );
    const user = userEvent.setup();
    renderApp("/profils");
    await user.click(await screen.findByRole("button", { name: /Yasmine/ }));
    await user.type(
      await screen.findByLabelText("Ta question pour Kotty"),
      "Pourquoi la mer est salée ?",
    );
    await user.click(screen.getByRole("button", { name: "Envoyer" }));

    const alert = await screen.findByRole("alert");
    expect(alert).toHaveTextContent(/n'a pas pu répondre/);
    await user.click(within(alert).getByRole("button", { name: /Réessayer/ }));

    expect(await screen.findByText(/minéraux des roches/)).toBeInTheDocument();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(calls).toBe(2);
  });
});
