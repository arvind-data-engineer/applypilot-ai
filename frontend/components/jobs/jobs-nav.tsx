"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const JOB_TABS = [
  { title: "All jobs", href: "/jobs" },
  { title: "Ranked", href: "/jobs/ranked" },
  { title: "Add job", href: "/jobs/add" },
  { title: "Import job", href: "/jobs/import" },
  { title: "Saved jobs", href: "/saved-jobs" },
];

/** Shared navigation for Phase 3 job discovery pages. */
export function JobsNav() {
  const pathname = usePathname();

  function isActive(href: string): boolean {
    if (href === "/jobs") {
      return pathname === "/jobs" || pathname === "/jobs/" || pathname === "/job-discovery";
    }
    if (href === "/saved-jobs") {
      return pathname === "/saved-jobs" || pathname.startsWith("/saved-jobs/");
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className="flex flex-wrap items-center gap-1 rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
      {JOB_TABS.map((tab) => (
        <Link
          key={tab.href}
          href={tab.href}
          aria-current={isActive(tab.href) ? "page" : undefined}
          className={cn(
            "rounded-md px-3 py-1.5 text-sm font-medium transition-colors",
            isActive(tab.href)
              ? "bg-blue-600 text-white"
              : "text-slate-600 hover:bg-slate-100 hover:text-slate-900",
          )}
        >
          {tab.title}
        </Link>
      ))}
    </div>
  );
}
