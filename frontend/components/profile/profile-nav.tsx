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
      <div className="flex flex-wrap items-center gap-1 rounded-lg border border-slate-200 bg-white p-1 shadow-sm">
        {PROFILE_TABS.map((tab) => (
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
    </div>
  );
}
