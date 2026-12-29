import type { ReactNode } from "react";

export function PageIntro({ title, accent, children }: {
  title: string;
  accent: string;
  children: ReactNode;
}) {
  return (
    <header className="mx-auto max-w-2xl text-center">
      <h1 className="text-balance text-3xl font-bold tracking-[-0.04em] text-white sm:text-5xl">
        {title} <span className="text-cyan-400">{accent}</span>
      </h1>
      <p className="mt-3 text-balance text-sm leading-relaxed text-slate-300 sm:text-base">{children}</p>
    </header>
  );
}

export function InfoPage({ children }: { children: ReactNode }) {
  return (
    <div className="lipi-page px-5 pb-24 pt-10 sm:pt-16">
      <div className="mx-auto max-w-4xl space-y-8 sm:space-y-10">{children}</div>
    </div>
  );
}
