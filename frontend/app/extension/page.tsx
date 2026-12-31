import Link from "next/link";
import { ArrowRight, CheckCircle2, FileText, Puzzle, ShieldCheck, UserRound } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";

const setupSteps = [
  {
    number: "01",
    title: "Finish your reusable profile",
    description: "Add your contact details, work history, education, and skills. ApplyPilot only fills values you have saved.",
    href: "/profile",
    action: "Complete profile",
    icon: UserRound,
  },
  {
    number: "02",
    title: "Add a resume",
    description: "Upload the resume you want ready for applications. Resume attachment from the extension is still in development.",
    href: "/resume-manager",
    action: "Open resumes",
    icon: FileText,
  },
  {
    number: "03",
    title: "Load ApplyPilot in Chrome",
    description: "Open chrome://extensions, enable Developer mode, choose Load unpacked, then select the extension folder inside this project.",
    href: "chrome://extensions",
    action: "Open Chrome extensions",
    icon: Puzzle,
  },
  {
    number: "04",
    title: "Review and fill each application page",
    description: "Open a job form, launch the ApplyPilot side panel, scan the page, review suggestions, and fill the fields you choose. Submit remains yours.",
    href: "/answers",
    action: "Manage saved answers",
    icon: CheckCircle2,
  },
];

export default function ExtensionSetupPage() {
  return (
    <div className="space-y-6" data-testid="extension-setup">
      <div>
        <Badge variant="info">CHROME EXTENSION · LOCAL MVP</Badge>
        <h1 className="mt-3 text-2xl font-semibold tracking-tight text-slate-900">Set up your application copilot</h1>
        <p className="mt-1 max-w-2xl text-sm leading-6 text-slate-500">Use the ApplyPilot side panel while you apply. Your profile and saved answers come from your local ApplyPilot backend.</p>
      </div>

      <Card className="border-blue-200 bg-blue-50/60">
        <CardContent className="flex items-start gap-3 p-4 sm:p-5">
          <ShieldCheck className="mt-0.5 h-5 w-5 shrink-0 text-blue-700" aria-hidden="true" />
          <div><p className="text-sm font-semibold text-slate-900">You review before anything is filled</p><p className="mt-1 text-sm text-slate-600">The extension scans only after you ask, lets you edit suggestions, and never submits a job application.</p></div>
        </CardContent>
      </Card>

      <section className="space-y-3" aria-label="Extension setup steps">
        {setupSteps.map((step) => {
          const Icon = step.icon;
          const isChrome = step.href.startsWith("chrome://");
          const action = <span className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-blue-700">{step.action}<ArrowRight className="h-3.5 w-3.5" aria-hidden="true" /></span>;
          return (
            <Card key={step.number}>
              <CardHeader className="flex-row items-start gap-4">
                <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-slate-100 text-slate-600"><Icon className="h-5 w-5" aria-hidden="true" /></span>
                <div className="min-w-0 flex-1"><p className="text-[10px] font-bold tracking-widest text-blue-700">STEP {step.number}</p><CardTitle className="mt-1 text-base">{step.title}</CardTitle><CardDescription className="mt-1 leading-5">{step.description}</CardDescription></div>
                {isChrome ? <code className="hidden rounded bg-slate-100 px-2 py-1 text-xs text-slate-700 sm:inline">chrome://extensions</code> : <Link href={step.href} className="hidden sm:inline-flex">{action}</Link>}
              </CardHeader>
              <CardContent className="pt-0 sm:hidden">{isChrome ? <code className="rounded bg-slate-100 px-2 py-1 text-xs text-slate-700">chrome://extensions</code> : <Link href={step.href}>{action}</Link>}</CardContent>
            </Card>
          );
        })}
      </section>

      <Card>
        <CardHeader><CardTitle>What this version can do today</CardTitle><CardDescription>Current product scope, stated plainly.</CardDescription></CardHeader>
        <CardContent className="grid gap-3 text-sm text-slate-600 sm:grid-cols-2">
          <p className="rounded-lg bg-slate-50 p-3">Fill common profile fields and reuse answers you saved for the same question.</p>
          <p className="rounded-lg bg-slate-50 p-3">Scan a page you choose and fill selected values after review.</p>
          <p className="rounded-lg bg-slate-50 p-3">Works as a local developer-loaded Chrome extension connected to this machine.</p>
          <p className="rounded-lg bg-amber-50 p-3 text-amber-800">ATS-specific multi-page flows, resume attachment, hosted accounts, and subscriptions are not available yet.</p>
        </CardContent>
      </Card>
    </div>
  );
}
