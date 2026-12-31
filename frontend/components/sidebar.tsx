"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  BookOpenCheck,
  CheckCircle2,
  FileText,
  LayoutDashboard,
  Puzzle,
  Search,
  Send,
  Settings,
  Target,
  X,
  type LucideIcon,
} from "lucide-react";

import { APP_NAME } from "@/lib/app-config";
import { cn } from "@/lib/utils";

export interface NavItem {
  title: string;
  href: string;
  icon: LucideIcon;
}

export const NAV_ITEMS: NavItem[] = [
  { title: "Dashboard", href: "/", icon: LayoutDashboard },
  { title: "Job Discovery", href: "/jobs", icon: Search },
  { title: "Resume Manager", href: "/resume-manager", icon: FileText },
  { title: "Job Matching", href: "/matching", icon: Target },
  { title: "Saved Answers", href: "/answers", icon: BookOpenCheck },
  { title: "Chrome Extension", href: "/extension", icon: Puzzle },
  { title: "Applications", href: "/applications", icon: Send },
  { title: "Approval Center", href: "/approval-center", icon: CheckCircle2 },
  { title: "Analytics", href: "/analytics", icon: BarChart3 },
  { title: "Settings", href: "/settings", icon: Settings },
];

interface SidebarProps {
  open: boolean;
  onClose: () => void;
}

export function Sidebar({ open, onClose }: SidebarProps) {
  const pathname = usePathname();

  return (
    <aside
      data-testid="sidebar"
      data-open={open ? "open" : "closed"}
      className={cn(
        "fixed inset-y-0 left-0 z-40 flex w-[268px] flex-col border-r border-white/[0.06] bg-[#10221d] text-slate-300 shadow-2xl shadow-slate-950/10 transition-transform duration-200 lg:translate-x-0",
        open ? "translate-x-0" : "-translate-x-full",
      )}
    >
      <div className="flex h-[76px] items-center justify-between border-b border-white/[0.07] px-5">
        <Link
          href="/"
          onClick={onClose}
          className="flex items-center gap-3 text-white"
        >
          <span className="grid h-10 w-10 place-items-center rounded-[14px] bg-[#c4f65b] text-base font-black tracking-[-0.08em] text-[#14231a] shadow-[0_4px_16px_rgba(196,246,91,.2)]">
            A
          </span>
          <span><span className="block text-[15px] font-semibold tracking-[-0.03em]">{APP_NAME}</span><span className="mt-0.5 block text-[9px] font-semibold uppercase tracking-[0.18em] text-slate-500">APPLICATION COPILOT</span></span>
        </Link>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close navigation"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
        >
          <X className="h-5 w-5" aria-hidden="true" />
        </button>
      </div>

      <nav aria-label="Main navigation" className="flex-1 overflow-y-auto px-3 pb-5 pt-6">
        <p className="mb-3 px-3 text-[9px] font-bold uppercase tracking-[0.2em] text-slate-500">Workspace</p>
        <div className="space-y-1">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname === item.href || pathname.startsWith(`${item.href}/`);
          const Icon = item.icon;

          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onClose}
              aria-current={isActive ? "page" : undefined}
              className={cn(
                "group relative flex items-center gap-3 rounded-xl px-3 py-[10px] text-[12px] font-medium transition-colors",
                isActive
                  ? "bg-white/[0.09] text-white shadow-[inset_0_0_0_1px_rgba(255,255,255,.05)]"
                  : "text-slate-400 hover:bg-white/[0.055] hover:text-slate-100",
              )}
            >
              <Icon className={cn("h-[17px] w-[17px] shrink-0 transition-colors", isActive ? "text-[#c4f65b]" : "text-slate-500 group-hover:text-slate-300")} aria-hidden="true" />
              {item.title}
              {isActive ? <span className="absolute bottom-2 left-0 top-2 w-[2px] rounded-r bg-[#c4f65b]" aria-hidden="true" /> : null}
            </Link>
          );
        })}
        </div>
      </nav>

      <div className="border-t border-white/[0.07] p-4">
        <div className="flex items-center gap-3 rounded-xl border border-white/[0.07] bg-white/[0.035] p-3">
          <span className="relative h-2 w-2 rounded-full bg-[#c4f65b]"><span className="absolute inset-0 animate-ping rounded-full bg-[#c4f65b]/50" /></span>
          <span><span className="block text-[10px] font-semibold text-slate-200">Local workspace</span><span className="mt-0.5 block text-[9px] text-slate-500">Your data stays on this machine</span></span>
        </div>
      </div>
    </aside>
  );
}
