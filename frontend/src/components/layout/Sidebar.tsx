"use client";

import React from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  LayoutDashboard,
  PenSquare,
  Link2,
  Calendar,
  Clock,
  CheckCircle2,
  FolderOpen,
  BarChart3,
  Briefcase,
  Settings,
  HelpCircle,
  Sparkles,
  ChevronDown,
  LogOut,
  X,
} from "lucide-react";
import { useAuth } from "@/context/AuthContext";

const NAV_ITEMS = [
  { label: "Dashboard", href: "/", icon: LayoutDashboard },
  { label: "Create Post", href: "/compose", icon: PenSquare },
  { label: "Connected Accounts", href: "/accounts", icon: Link2 },
  { label: "Content Calendar", href: "/calendar", icon: Calendar },
  { label: "Scheduled Posts", href: "/scheduled", icon: Clock },
  { label: "Published Posts", href: "/published", icon: CheckCircle2 },
  { label: "Media Library", href: "/media", icon: FolderOpen },
  { label: "Analytics", href: "/analytics", icon: BarChart3 },
  { label: "Workspace", href: "/workspace", icon: Briefcase },
  { label: "Settings", href: "/settings", icon: Settings },
  { label: "Help & Support", href: "/support", icon: HelpCircle },
];

export function Sidebar({
  mobileOpen,
  onClose,
}: {
  mobileOpen: boolean;
  onClose: () => void;
}) {
  const pathname = usePathname();
  const { user, workspaces, currentWorkspace, switchWorkspace, logout } =
    useAuth();

  const content = (
    <aside className="flex flex-col h-full w-64 bg-black border-r border-zinc-800/80 select-none">
      {/* Brand Header */}
      <div className="flex items-center justify-between px-5 h-16 border-b border-zinc-800/80">
        <Link href="/" className="flex items-center gap-2.5 group">
          <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-violet-600 to-rose-600 flex items-center justify-center shadow-lg shadow-violet-600/20">
            <Sparkles className="w-4 h-4 text-white" />
          </div>
          <div>
            <span className="font-semibold text-white tracking-tight text-sm block">
              SocialSync
            </span>
            <span className="text-[10px] text-zinc-500 block leading-none">
              One Post. Everywhere.
            </span>
          </div>
        </Link>
        <button
          onClick={onClose}
          className="lg:hidden p-1.5 rounded-lg text-zinc-400 hover:text-white hover:bg-zinc-900"
          aria-label="Close navigation"
        >
          <X className="w-4 h-4" />
        </button>
      </div>

      {/* Workspace Switcher */}
      {workspaces.length > 0 && (
        <div className="px-3 pt-3 pb-1">
          <div className="relative">
            <select
              value={currentWorkspace?.id || ""}
              onChange={(e) => switchWorkspace(e.target.value)}
              aria-label="Select Workspace"
              className="w-full appearance-none bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 pr-8 text-xs font-medium text-zinc-200 focus:outline-none focus:border-violet-500 transition-colors cursor-pointer"
            >
              {workspaces.map((ws) => (
                <option key={ws.id} value={ws.id}>
                  {ws.name} ({ws.role})
                </option>
              ))}
            </select>
            <ChevronDown className="w-3.5 h-3.5 text-zinc-500 absolute right-2.5 top-1/2 -translate-y-1/2 pointer-events-none" />
          </div>
        </div>
      )}

      {/* Navigation Links */}
      <nav className="flex-1 overflow-y-auto px-3 py-3 space-y-0.5">
        {NAV_ITEMS.map((item) => {
          const isActive =
            item.href === "/"
              ? pathname === "/"
              : pathname.startsWith(item.href);
          const Icon = item.icon;
          return (
            <Link
              key={item.href}
              href={item.href}
              onClick={onClose}
              className={`flex items-center gap-3 px-3 py-2 rounded-lg text-sm font-medium transition-all ${
                isActive
                  ? "bg-violet-600/15 text-violet-300 border border-violet-500/25 shadow-sm"
                  : "text-zinc-400 hover:text-zinc-100 hover:bg-zinc-900/80 border border-transparent"
              }`}
            >
              <Icon
                className={`w-4 h-4 shrink-0 ${
                  isActive ? "text-violet-400" : "text-zinc-500"
                }`}
              />
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </nav>

      {/* User Footer */}
      <div className="p-3 border-t border-zinc-800/80">
        {user ? (
          <div className="flex items-center justify-between gap-2 px-2 py-1.5 rounded-lg bg-zinc-950/80 border border-zinc-800/60">
            <div className="min-w-0">
              <p className="text-xs font-medium text-zinc-200 truncate">
                {user.full_name}
              </p>
              <p className="text-[11px] text-zinc-500 truncate">{user.email}</p>
            </div>
            <button
              onClick={logout}
              title="Sign out"
              className="p-1.5 rounded-md text-zinc-400 hover:text-rose-400 hover:bg-zinc-900 transition-colors"
            >
              <LogOut className="w-4 h-4" />
            </button>
          </div>
        ) : (
          <Link
            href="/login"
            className="block w-full text-center py-2 px-3 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium transition-colors"
          >
            Sign In
          </Link>
        )}
      </div>
    </aside>
  );

  return (
    <>
      {/* Desktop sidebar */}
      <div className="hidden lg:block shrink-0 h-screen sticky top-0">
        {content}
      </div>

      {/* Mobile overlay drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/75 backdrop-blur-sm"
            onClick={onClose}
          />
          <div className="relative z-10 h-full">{content}</div>
        </div>
      )}
    </>
  );
}

