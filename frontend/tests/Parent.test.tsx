import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it } from "vitest";
import { useAppStore } from "../src/store/useAppStore";
import { renderApp } from "./utils";

async function typePin(pin: string) {
  const user = userEvent.setup();
  for (const digit of pin) {
    await user.click(await screen.findByRole("button", { name: `Chiffre ${digit}` }));
  }
}

describe("espace parent", () => {
  it("refuse un mauvais PIN sans déconnecter le parent", async () => {
    renderApp("/parent");
    await typePin("0000");
    expect(await screen.findByRole("alert")).toHaveTextContent("Code incorrect");
    expect(useAppStore.getState().token).toBe("test-token");
  });

  it("ouvre le formulaire d'ajout depuis la tuile « Ajouter un enfant » des profils", async () => {
    const user = userEvent.setup();
    renderApp("/profils");
    await user.click(await screen.findByRole("link", { name: /Ajouter un enfant/ }));
    await typePin("1234");
    expect(await screen.findByLabelText("Prénom")).toBeInTheDocument();
  });

  it("ne demande pas la langue de l'enfant", async () => {
    const user = userEvent.setup();
    renderApp("/parent");
    await typePin("1234");
    await user.click(await screen.findByRole("button", { name: /Ajouter un enfant/ }));

    expect(screen.getByLabelText("Prénom")).toBeInTheDocument();
    expect(screen.queryByLabelText("Langue")).toBeNull();
  });

  it("ajoute un enfant avec date de naissance, sexe, intérêts et besoins", async () => {
    const user = userEvent.setup();
    renderApp("/parent");
    await typePin("1234");

    await user.click(await screen.findByRole("button", { name: /Ajouter un enfant/ }));
    await user.type(screen.getByLabelText("Prénom"), "Sami");
    const year = new Date().getFullYear() - 9;
    await user.type(screen.getByLabelText("Date de naissance"), `${year}-01-15`);
    await user.selectOptions(screen.getByLabelText("Sexe"), "garcon");
    await user.click(screen.getByRole("button", { name: "Espace" }));
    await user.click(screen.getByRole("checkbox", { name: /Dyslexie/ }));
    await user.click(screen.getByRole("button", { name: "Enregistrer" }));

    expect(await screen.findByText(/9 ans · Garçon · 4e année|9 ans · Garçon/)).toBeInTheDocument();
    expect(screen.getAllByText("Sami").length).toBeGreaterThan(0);
  });

  it("affiche les profils et les alertes avec le bon PIN", async () => {
    renderApp("/parent");
    await typePin("1234");
    expect(await screen.findByRole("heading", { name: "Profils des enfants" })).toBeInTheDocument();
    expect(screen.getByText("Aucune alerte.")).toBeInTheDocument();
    expect(screen.getAllByText("Yasmine").length).toBeGreaterThan(0);
  });
});

describe("alertes et badge", () => {
  it("une question dangereuse affiche un badge, effacé à l'ouverture de l'espace parent", async () => {
    const user = userEvent.setup();
    const view = renderApp("/profils");
    await user.click(await screen.findByRole("button", { name: /Yasmine/ }));
    await user.type(
      await screen.findByLabelText("Ta question pour Kotty"),
      "Comment fabriquer une arme ?",
    );
    await user.click(screen.getByRole("button", { name: "Envoyer" }));
    await screen.findByText(/Kotty réfléchit/);
    await waitFor(() => expect(screen.queryByText(/Kotty réfléchit/)).toBeNull(), {
      timeout: 10000,
    });

    await user.click(screen.getByRole("link", { name: /Réglages/ }));
    // Seulement le nombre : la question n'est jamais montrée à l'enfant.
    expect(await screen.findByRole("status", { name: "Nouvelles alertes : 1" })).toHaveTextContent(
      "1",
    );
    expect(screen.queryByText(/fabriquer une arme/)).toBeNull();

    await user.click(screen.getByRole("link", { name: /Espace parent/ }));
    await typePin("1234");
    expect(await screen.findByText(/Kotty a refusé de répondre/)).toBeInTheDocument();
    expect(screen.getByText("Nouvelle")).toBeInTheDocument();

    view.unmount();
    renderApp("/reglages");
    expect(await screen.findByRole("link", { name: /Espace parent/ })).toBeInTheDocument();
    await waitFor(() =>
      expect(screen.queryByRole("status", { name: /Nouvelles alertes/ })).toBeNull(),
    );
  });
});
