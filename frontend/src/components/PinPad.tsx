import { motion } from "framer-motion";
import { useState } from "react";
import { useTranslation } from "react-i18next";
import { RESSORT } from "../lib/motion";
import { Icon } from "./Icon";
import { Notice } from "./Notice";

const PIN_LENGTH = 4;
const KEYS = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "", "0", "⌫"];

interface PinPadProps {
  onComplete: (pin: string) => void;
  error?: boolean;
  disabled?: boolean;
}

/** Clavier numérique à gros boutons pour le code PIN parent. */
export function PinPad({ onComplete, error, disabled }: PinPadProps) {
  const { t } = useTranslation();
  const [pin, setPin] = useState("");

  const press = (key: string) => {
    if (key === "⌫") return setPin((p) => p.slice(0, -1));
    const next = (pin + key).slice(0, PIN_LENGTH);
    setPin(next);
    if (next.length === PIN_LENGTH) {
      onComplete(next);
      setPin("");
    }
  };

  return (
    <div className="flex flex-col items-center gap-6">
      <div className="flex gap-4" aria-hidden="true">
        {Array.from({ length: PIN_LENGTH }, (_, i) => (
          <motion.span
            key={i}
            animate={{ scale: i < pin.length ? 1.15 : 1 }}
            transition={RESSORT}
            className={`h-4 w-4 rounded-full border-2 transition-colors duration-200 ${
              i < pin.length ? "border-ciel-fonce bg-ciel-fonce" : "border-encre/30"
            }`}
          />
        ))}
      </div>
      {error && (
        <Notice tone="danger" role="alert" important>
          {t("parent.pinError")}
        </Notice>
      )}
      <div className="grid grid-cols-3 gap-3" dir="ltr">
        {KEYS.map((key, i) =>
          key === "" ? (
            <span key={i} />
          ) : (
            <button
              key={i}
              type="button"
              disabled={disabled}
              onClick={() => press(key)}
              aria-label={key === "⌫" ? t("parent.erase") : t("parent.pinDigit", { digit: key })}
              className="flex h-16 w-16 items-center justify-center rounded-full border border-ligne bg-white text-2xl font-bold shadow-doux transition-[transform,background-color] duration-150 ease-(--ease-doux) hover:bg-papier active:scale-90 disabled:opacity-50"
            >
              {key === "⌫" ? <Icon name="back" size={22} /> : key}
            </button>
          ),
        )}
      </div>
    </div>
  );
}
