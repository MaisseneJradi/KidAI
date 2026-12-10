import { useEffect, useState } from "react";

/** « Toujours » saluer Kotty : un cri toutes les `period` ms, qui dure `length` ms. */
export function useCheerLoop(period = 6500, length = 2200): boolean {
  const [cheer, setCheer] = useState(true);
  useEffect(() => {
    let off: ReturnType<typeof setTimeout>;
    const start = () => {
      setCheer(true);
      off = setTimeout(() => setCheer(false), length);
    };
    start();
    const loop = setInterval(start, period);
    return () => {
      clearInterval(loop);
      clearTimeout(off);
    };
  }, [period, length]);
  return cheer;
}
