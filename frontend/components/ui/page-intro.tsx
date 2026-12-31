import type { ReactNode } from "react";

export function PageIntro({
  eyebrow,
  title,
  description,
  children,
  titleTestId,
}: {
  eyebrow: string;
  title: string;
  description: string;
  children?: ReactNode;
  titleTestId?: string;
}) {
  return (
    <header className="flex flex-col justify-between gap-4 border-b border-[#e8eae4] pb-5 sm:flex-row sm:items-end">
      <div className="min-w-0">
        <p className="text-[9px] font-bold uppercase tracking-[0.2em] text-emerald-700">{eyebrow}</p>
        <h1 data-testid={titleTestId} className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.045em] text-slate-950 sm:text-[32px]">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">{description}</p>
      </div>
      {children ? <div className="flex shrink-0 flex-wrap items-center gap-2">{children}</div> : null}
    </header>
  );
}
