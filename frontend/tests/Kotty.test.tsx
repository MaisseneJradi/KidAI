import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { Kotty, type KottyMood } from "../src/components/Kotty";

describe("Kotty", () => {
  it.each<KottyMood>(["play", "wave", "think", "wonder", "reassure"])(
    "s'affiche dans l'état %s",
    (mood) => {
      render(<Kotty mood={mood} />);
      const img = screen.getByRole("img", { name: /Kotty/ });
      expect(img).toHaveAttribute("data-mood", mood);
    },
  );

  it("peut s'asseoir (petit, à côté de la conversation)", () => {
    render(<Kotty mood="wonder" sitting />);
    expect(screen.getByRole("img", { name: /Kotty/ })).toHaveAttribute("data-sitting", "true");
  });

  it("trois poupées crient « Kotty ! » quand elles font la fête", () => {
    const { container, rerender } = render(<Kotty mood="play" />);
    expect(container.textContent).not.toContain("Kotty !");
    rerender(<Kotty mood="play" cheer />);
    expect(screen.getByRole("img", { name: /trois petites poupées/ })).toHaveAttribute(
      "data-cheer",
      "true",
    );
    expect(container.textContent?.match(/Kotty !/g)).toHaveLength(3);
  });
});
