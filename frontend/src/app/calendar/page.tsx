"use client";

import React, { useEffect, useMemo, useState } from "react";
import { ChevronLeft, ChevronRight, Loader2 } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest } from "@/lib/api";
import { Post } from "@/types";

export default function CalendarPage() {
  const { currentWorkspace } = useAuth();
  const [posts, setPosts] = useState<Post[]>([]);
  const [loading, setLoading] = useState(true);
  const [viewMode, setViewMode] = useState<"month" | "week" | "day">("month");
  const [anchorDate, setAnchorDate] = useState(() => new Date());

  useEffect(() => {
    if (!currentWorkspace) return;
    setLoading(true);
    apiRequest<Post[]>("/api/scheduler/calendar")
      .then(setPosts)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [currentWorkspace?.id]);

  const calendarDays = useMemo(() => {
    const year = anchorDate.getFullYear();
    const month = anchorDate.getMonth();

    if (viewMode === "day") {
      return [new Date(year, month, anchorDate.getDate())];
    }

    if (viewMode === "week") {
      const start = new Date(anchorDate);
      start.setDate(anchorDate.getDate() - anchorDate.getDay());
      return Array.from({ length: 7 }, (_, i) => {
        const d = new Date(start);
        d.setDate(start.getDate() + i);
        return d;
      });
    }

    const firstDay = new Date(year, month, 1);
    const startOffset = firstDay.getDay();
    const daysInMonth = new Date(year, month + 1, 0).getDate();
    const totalCells = Math.ceil((startOffset + daysInMonth) / 7) * 7;

    return Array.from({ length: totalCells }, (_, idx) => {
      return new Date(year, month, 1 - startOffset + idx);
    });
  }, [anchorDate, viewMode]);

  const shiftPeriod = (dir: -1 | 1) => {
    const next = new Date(anchorDate);
    if (viewMode === "month") next.setMonth(next.getMonth() + dir);
    else if (viewMode === "week") next.setDate(next.getDate() + dir * 7);
    else next.setDate(next.getDate() + dir);
    setAnchorDate(next);
  };

  const postsOnDate = (day: Date) => {
    const key = day.toDateString();
    return posts.filter((p) => {
      const ts = p.scheduled_at || p.published_at || p.created_at;
      return new Date(ts).toDateString() === key;
    });
  };

  return (
    <AppShell
      title="Content Calendar"
      subtitle="Plan and inspect your scheduled and published content across daily, weekly, and monthly views"
    >
      <div className="space-y-4">
        {/* Controls */}
        <div className="glass-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex items-center gap-2">
            <button
              onClick={() => shiftPeriod(-1)}
              className="p-2 rounded-lg border border-zinc-800 bg-zinc-950 text-zinc-300 hover:text-white"
            >
              <ChevronLeft className="w-4 h-4" />
            </button>
            <h2 className="text-sm font-semibold text-white min-w-[160px] text-center">
              {anchorDate.toLocaleDateString(undefined, {
                month: "long",
                year: "numeric",
                ...(viewMode === "day" ? { day: "numeric" } : {}),
              })}
            </h2>
            <button
              onClick={() => shiftPeriod(1)}
              className="p-2 rounded-lg border border-zinc-800 bg-zinc-950 text-zinc-300 hover:text-white"
            >
              <ChevronRight className="w-4 h-4" />
            </button>
          </div>

          <div className="flex bg-zinc-950 p-1 rounded-lg border border-zinc-800 self-start">
            {(["month", "week", "day"] as const).map((m) => (
              <button
                key={m}
                onClick={() => setViewMode(m)}
                className={`px-3 py-1 rounded-md text-xs capitalize ${
                  viewMode === m
                    ? "bg-violet-600 text-white"
                    : "text-zinc-400 hover:text-white"
                }`}
              >
                {m}
              </button>
            ))}
          </div>
        </div>

        {loading ? (
          <div className="py-20 flex items-center justify-center text-zinc-400 text-xs gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading calendar...
          </div>
        ) : (
          <div
            className={`grid gap-2 ${
              viewMode === "day"
                ? "grid-cols-1"
                : "grid-cols-1 sm:grid-cols-7"
            }`}
          >
            {calendarDays.map((day) => {
              const dayPosts = postsOnDate(day);
              const isToday = day.toDateString() === new Date().toDateString();
              const isCurrentMonth = day.getMonth() === anchorDate.getMonth();
              return (
                <div
                  key={day.toISOString()}
                  className={`glass-card p-3 min-h-[130px] space-y-2 ${
                    !isCurrentMonth && viewMode === "month" ? "opacity-45" : ""
                  } ${isToday ? "border-violet-500/60" : ""}`}
                >
                  <div className="flex items-center justify-between text-xs">
                    <span
                      className={`font-medium ${
                        isToday ? "text-violet-400" : "text-zinc-400"
                      }`}
                    >
                      {day.toLocaleDateString(undefined, {
                        weekday: viewMode === "month" ? undefined : "short",
                        day: "numeric",
                      })}
                    </span>
                    {dayPosts.length > 0 && (
                      <span className="text-[10px] text-zinc-500">
                        {dayPosts.length}
                      </span>
                    )}
                  </div>
                  <div className="space-y-1.5">
                    {dayPosts.map((p) => (
                      <div
                        key={p.id}
                        className="p-2 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1"
                      >
                        <p className="text-[11px] font-medium text-white truncate">
                          {p.title || p.base_caption || "Post"}
                        </p>
                        <div className="flex flex-wrap gap-1">
                          {p.targets.map((t) => (
                            <PlatformBadge key={t.id} platform={t.platform} />
                          ))}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </AppShell>
  );
}

