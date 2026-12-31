import Link from "next/link";
import { ArrowRight, ArrowUpRight, Bell, CheckCircle2, CircleHelp, LockKeyhole, Send, Settings2, ShieldCheck } from "lucide-react";

import { Badge } from "@/components/ui/badge";

interface PhasePlaceholderProps {
  title: string;
  description: string;
}

const PAGE_CONTENT: Record<string, {
  eyebrow: string;
  headline: string;
  detail: string;
  action: string;
  href: string;
  icon: typeof Send;
  items: { title: string; detail: string; icon: typeof Send }[];
}> = {
  Applications: {
    eyebrow: "APPLICATION TRACKER",
    headline: "Keep the whole search in view.",
    detail: "Application tracking is not connected yet. Your saved roles and match results are ready to use while the tracker is being built.",
    action: "Review saved roles",
    href: "/saved-jobs",
    icon: Send,
    items: [
      { title: "Application timeline", detail: "Record when you applied and what happened next.", icon: CheckCircle2 },
      { title: "Follow-up reminders", detail: "Keep interview and follow-up dates close to each role.", icon: Bell },
      { title: "Outcome history", detail: "See the path from saved role to final decision.", icon: ArrowUpRight },
    ],
  },
  "Approval Center": {
    eyebrow: "REVIEW BEFORE FILLING",
    headline: "Every answer deserves a final look.",
    detail: "The review step currently lives in the Chrome side panel. Scan a form there to edit, select, and fill suggestions one field at a time.",
    action: "Open extension setup",
    href: "/extension",
    icon: ShieldCheck,
    items: [
      { title: "Edit suggestions", detail: "Change a suggested value before it reaches the form.", icon: Settings2 },
      { title: "Skip uncertain fields", detail: "Leave a field untouched when the profile does not support an answer.", icon: CircleHelp },
      { title: "Remember answers", detail: "Choose which responses to keep for another application.", icon: LockKeyhole },
    ],
  },
  Settings: {
    eyebrow: "WORKSPACE PREFERENCES",
    headline: "Your job search, your rules.",
    detail: "Workspace and account preferences are not available yet. You can already tune match scoring and manage the information ApplyPilot uses.",
    action: "Tune match scoring",
    href: "/matching",
    icon: Settings2,
    items: [
      { title: "Match priorities", detail: "Adjust the balance of skills, experience, education, and preferences.", icon: CheckCircle2 },
      { title: "Your application profile", detail: "Review the details used for job matches and form suggestions.", icon: ShieldCheck },
      { title: "Saved responses", detail: "Edit or remove remembered question answers at any time.", icon: CircleHelp },
    ],
  },
};

export function PhasePlaceholder({ title, description }: PhasePlaceholderProps) {
  const content = PAGE_CONTENT[title] ?? PAGE_CONTENT.Settings;
  const PrimaryIcon = content.icon;

  return (
    <div className="space-y-6" data-testid={`planned-page-${title.toLowerCase().replaceAll(" ", "-")}`}>
      <header className="border-b border-[#e8eae4] pb-5">
        <p className="text-[9px] font-bold uppercase tracking-[0.2em] text-emerald-700">{content.eyebrow}</p>
        <h1 className="mt-2 text-[28px] font-semibold leading-tight tracking-[-0.045em] text-slate-950 sm:text-[32px]">{title}</h1>
        <p className="mt-2 max-w-2xl text-sm leading-6 text-slate-500">{description}</p>
      </header>

      <section className="relative isolate overflow-hidden rounded-[26px] bg-[#10251f] p-6 text-white shadow-[0_22px_60px_-35px_rgba(16,37,31,.65)] sm:p-9">
        <div className="pointer-events-none absolute -right-16 -top-28 -z-10 h-72 w-72 rounded-full border border-white/[0.07]" />
        <Badge variant="info">IN DEVELOPMENT</Badge>
        <div className="mt-5 grid gap-6 sm:grid-cols-[minmax(0,1fr)_auto] sm:items-end">
          <div className="max-w-2xl"><h2 className="text-3xl font-medium leading-[1.1] tracking-[-0.04em] sm:text-4xl">{content.headline}</h2><p className="mt-4 max-w-xl text-sm leading-6 text-slate-300">{content.detail}</p></div>
          <Link href={content.href} className="inline-flex h-11 items-center justify-center gap-2 rounded-xl bg-[#c4f65b] px-4 text-sm font-semibold text-[#14231a] transition hover:bg-[#d3ff73]"><PrimaryIcon className="h-4 w-4" aria-hidden="true" />{content.action}<ArrowRight className="h-4 w-4" aria-hidden="true" /></Link>
        </div>
      </section>

      <section className="grid gap-3 md:grid-cols-3" aria-label={`${title} workflow preview`}>
        {content.items.map((item, index) => {
          const Icon = item.icon;
          return <article key={item.title} className="rounded-2xl border border-[#e8eae4] bg-white p-5"><div className="flex items-center justify-between"><span className="grid h-10 w-10 place-items-center rounded-xl bg-[#f2f5ec] text-emerald-900"><Icon className="h-4 w-4" aria-hidden="true" /></span><span className="text-[10px] font-semibold tracking-widest text-slate-300">0{index + 1}</span></div><h3 className="mt-5 text-sm font-semibold text-slate-900">{item.title}</h3><p className="mt-2 text-xs leading-5 text-slate-500">{item.detail}</p></article>;
        })}
      </section>

      <Link href="/" className="inline-flex items-center gap-2 text-xs font-semibold text-emerald-800 hover:text-emerald-600"><ArrowRight className="h-3.5 w-3.5 rotate-180" aria-hidden="true" />Back to your workspace</Link>
    </div>
  );
}
