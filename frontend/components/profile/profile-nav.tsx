"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

import { cn } from "@/lib/utils";

const PROFILE_TABS = [
  { title: "Profile", href: "/profile" },
  { title: "Experience", href: "/profile/experience" },
  { title: "Education", href: "/profile/education" },
  { title: "Skills", href: "/profile/skills" },
  { title: "Resumes", href: "/resume-manager" },
];

/** Shared navigation for Phase 2 profile and resume pages. */
export function ProfileNav() {
  const pathname = usePathname();

  function isActive(href: string): boolean {
    if (href === "/resume-manager") {
      return pathname === "/resume-manager" || pathname.startsWith("/resume-manager/");
    }
    if (href === "/profile") {
      return pathname === "/profile" || pathname === "/profile/";
    }
    return pathname === href || pathname.startsWith(`${href}/`);
  }

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-1 rounded-2xl border border-[#e8eae4] bg-white p-1.5 shadow-sm shadow-slate-900/[0.02]">
        {PROFILE_TABS.map((tab) => (
          <Link
            key={tab.href}
            href={tab.href}
            aria-current={isActive(tab.href) ? "page" : undefined}
            className={cn(
              "rounded-xl px-3.5 py-2 text-xs font-semibold transition-colors",
              isActive(tab.href)
                ? "bg-emerald-950 text-white shadow-sm"
                : "text-slate-500 hover:bg-[#f4f6ef] hover:text-slate-900",
            )}
          >
            {tab.title}
          </Link>
        ))}
      </div>
    </div>
  );
}
