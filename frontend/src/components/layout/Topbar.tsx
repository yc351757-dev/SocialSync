"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Bell, Menu, Plus, CheckCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { NotificationItem } from "@/types";

export function Topbar({
  title,
  subtitle,
  onOpenMobileNav,
}: {
  title?: string;
  subtitle?: string;
  onOpenMobileNav: () => void;
}) {
  const { user, currentWorkspace } = useAuth();
  const [notifications, setNotifications] = useState<NotificationItem[]>([]);
  const [openBell, setOpenBell] = useState(false);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  const fetchNotifications = async () => {
    if (!user || !currentWorkspace) return;
    try {
      const items = await apiRequest<NotificationItem[]>("/api/notifications");
      setNotifications(items);
    } catch {
      // ignore silently on initial load
    }
  };

  useEffect(() => {
    fetchNotifications();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [user?.id, currentWorkspace?.id]);

  const markAllRead = async () => {
    try {
      await apiRequest("/api/notifications/read-all", { method: "POST" });
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      // ignore
    }
  };

  return (
    <header className="h-16 border-b border-zinc-800/80 bg-[#09090b]/90 backdrop-blur-md sticky top-0 z-30 px-4 sm:px-6 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <button
          onClick={onOpenMobileNav}
          className="lg:hidden p-2 rounded-lg border border-zinc-800 bg-zinc-950 text-zinc-300 hover:text-white"
          aria-label="Open navigation"
        >
          <Menu className="w-4 h-4" />
        </button>
        <div className="min-w-0">
          {title && (
            <h1 className="text-base sm:text-lg font-semibold text-white truncate">
              {title}
            </h1>
          )}
          {subtitle && (
            <p className="text-xs text-zinc-400 truncate hidden sm:block">
              {subtitle}
            </p>
          )}
        </div>
      </div>

      <div className="flex items-center gap-2.5">
        {user && (
          <span className="hidden md:inline-flex items-center px-2.5 py-1 rounded-md text-[11px] font-mono bg-zinc-900 border border-zinc-800 text-zinc-400">
            {user.timezone || "UTC"}
          </span>
        )}

        {/* Notifications Bell */}
        <div className="relative">
          <button
            onClick={() => {
              setOpenBell((prev) => !prev);
              if (!openBell) fetchNotifications();
            }}
            className="relative p-2 rounded-lg border border-zinc-800 bg-zinc-950 text-zinc-400 hover:text-white hover:border-zinc-700 transition-colors"
            aria-label="Notifications"
          >
            <Bell className="w-4 h-4" />
            {unreadCount > 0 && (
              <span className="absolute -top-1 -right-1 w-4 h-4 rounded-full bg-rose-600 text-[10px] font-bold text-white flex items-center justify-center">
                {unreadCount > 9 ? "9+" : unreadCount}
              </span>
            )}
          </button>

          {openBell && (
            <div className="absolute right-0 mt-2 w-80 sm:w-96 bg-[#111114] border border-zinc-800 rounded-xl shadow-2xl overflow-hidden z-50">
              <div className="flex items-center justify-between px-4 py-3 border-b border-zinc-800">
                <span className="text-xs font-semibold text-white">
                  Notifications
                </span>
                {unreadCount > 0 && (
                  <button
                    onClick={markAllRead}
                    className="inline-flex items-center gap-1 text-[11px] text-violet-400 hover:text-violet-300"
                  >
                    <CheckCheck className="w-3.5 h-3.5" />
                    Mark all read
                  </button>
                )}
              </div>
              <div className="max-h-80 overflow-y-auto divide-y divide-zinc-800/60">
                {notifications.length === 0 ? (
                  <div className="px-4 py-8 text-center text-xs text-zinc-500">
                    No notifications yet.
                  </div>
                ) : (
                  notifications.slice(0, 12).map((n) => (
                    <div
                      key={n.id}
                      className={`px-4 py-3 text-xs ${
                        n.is_read ? "opacity-65" : "bg-violet-500/5"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-medium text-zinc-200">
                          {n.title}
                        </span>
                        <span className="text-[10px] text-zinc-500">
                          {new Date(n.created_at).toLocaleDateString()}
                        </span>
                      </div>
                      <p className="text-zinc-400 mt-1">{n.message}</p>
                    </div>
                  ))
                )}
              </div>
            </div>
          )}
        </div>

        {/* Quick Create Post Button */}
        <Link
          href="/compose"
          className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs sm:text-sm font-medium transition-colors shadow-lg shadow-violet-600/20"
        >
          <Plus className="w-4 h-4" />
          <span>Create Post</span>
        </Link>
      </div>
    </header>
  );
}

