import type { ReactNode } from "react";

/**
 * Le Jardin de Kotty : l'illustration originale du jardin (public/jardin, la même que
 * l'accueil), recadrée sur la prairie. Les poupées de Kotty se posent par-dessus (`children`).
 */
export function Garden({ children, className = "" }: { children?: ReactNode; className?: string }) {
  return (
    <div className={`relative overflow-hidden ${className}`}>
      <img
        src="/jardin/jardin-768.webp"
        srcSet="/jardin/jardin-768.webp 768w, /jardin/jardin-1536.webp 1536w"
        sizes="(min-width: 768px) 720px, 100vw"
        alt=""
        aria-hidden="true"
        className="absolute inset-0 h-full w-full object-cover object-[60%_70%]"
      />
      <div className="relative h-full">{children}</div>
    </div>
  );
}
