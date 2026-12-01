"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Link2,
  CheckCircle2,
  Clock,
  Eye,
  Heart,
  Plus,
  ArrowUpRight,
  AlertCircle,
  Loader2,
  CalendarClock,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge, PlatformIcon } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import { DashboardSummary } from "@/types";

export default function DashboardPage() {
  const { currentWorkspace } = useAuth();
  const [data, setData] = useState<DashboardSummary | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!currentWorkspace) return;
    setLoading(true);
    setError("");
    apiRequest<DashboardSummary>("/api/analytics/dashboard")
      .then(setData)
      .catch((err) => {
        setError(err instanceof ApiError ? err.message : "Failed to load dashboard.");
      })
      .finally(() => setLoading(false));
  }, [currentWorkspace?.id]);

  const formatMetric = (val: number | null | undefined) => {
    if (val === null || val === undefined) return "Unavailable";
    return val.toLocaleString();
  };

  const maxViews =
    data && data.performance_series.length > 0
      ? Math.max(...data.performance_series.map((p) => p.views), 1)
      : 1;

  return (
    <AppShell
      title="Dashboard"
      subtitle="Overview of your connected channels, publishing pipeline, and performance"
    >
      {loading ? (
        <div className="flex items-center justify-center py-24 text-zinc-400 gap-2">
          <Loader2 className="w-5 h-5 animate-spin text-violet-500" />
          <span className="text-sm">Loading dashboard metrics...</span>
        </div>
      ) : error ? (
        <div className="glass-card p-6 border-rose-500/30 bg-rose-500/5 flex items-center gap-3 text-rose-300 text-sm">
          <AlertCircle className="w-5 h-5 shrink-0" />
          <span>{error}</span>
        </div>
      ) : data ? (
        <div className="space-y-6">
          {/* KPI Cards */}
          <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-5 gap-4">
            <div className="glass-card p-5 space-y-2 hover:border-zinc-700 transition-colors">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Connected Accounts</span>
                <Link2 className="w-4 h-4 text-violet-400" />
              </div>
              <div className="text-2xl font-semibold text-white">
                {data.connected_accounts_count}
              </div>
              <p className="text-[11px] text-zinc-500">
                Facebook, Instagram &amp; YouTube
              </p>
            </div>

            <div className="glass-card p-5 space-y-2 hover:border-zinc-700 transition-colors">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Published Posts</span>
                <CheckCircle2 className="w-4 h-4 text-emerald-400" />
              </div>
              <div className="text-2xl font-semibold text-white">
                {data.published_posts_count}
              </div>
              <p className="text-[11px] text-zinc-500">Completed across channels</p>
            </div>

            <div className="glass-card p-5 space-y-2 hover:border-zinc-700 transition-colors">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Scheduled Posts</span>
                <Clock className="w-4 h-4 text-amber-400" />
              </div>
              <div className="text-2xl font-semibold text-white">
                {data.scheduled_posts_count}
              </div>
              <p className="text-[11px] text-zinc-500">Queued in publishing engine</p>
            </div>

            <div className="glass-card p-5 space-y-2 hover:border-zinc-700 transition-colors">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Total Views</span>
                <Eye className="w-4 h-4 text-sky-400" />
              </div>
              <div className="text-2xl font-semibold text-white">
                {formatMetric(data.total_views)}
              </div>
              <p className="text-[11px] text-zinc-500">
                {data.total_views === null ? "Sync official API analytics" : "Official API metric"}
              </p>
            </div>

            <div className="glass-card p-5 space-y-2 hover:border-zinc-700 transition-colors">
              <div className="flex items-center justify-between text-xs text-zinc-400">
                <span>Total Engagement</span>
                <Heart className="w-4 h-4 text-rose-400" />
              </div>
              <div className="text-2xl font-semibold text-white">
                {formatMetric(data.total_engagement)}
              </div>
              <p className="text-[11px] text-zinc-500">
                {data.total_engagement === null ? "Sync official API analytics" : "Likes, comments & shares"}
              </p>
            </div>
          </div>

          {/* Performance Chart & Connected Accounts */}
          <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
            <div className="lg:col-span-2 glass-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold text-white">
                    Account Performance
                  </h2>
                  <p className="text-xs text-zinc-400">
                    Synced views and engagement across connected platforms
                  </p>
                </div>
                <Link
                  href="/analytics"
                  className="text-xs text-violet-400 hover:text-violet-300 inline-flex items-center gap-1"
                >
                  Full Analytics <ArrowUpRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              {data.performance_series.length === 0 ? (
                <div className="h-52 rounded-lg border border-dashed border-zinc-800 flex flex-col items-center justify-center text-center p-6 space-y-2">
                  <p className="text-sm text-zinc-300 font-medium">
                    No synced performance snapshots yet
                  </p>
                  <p className="text-xs text-zinc-500 max-w-md">
                    Connect a real Facebook Page, Instagram Professional account, or YouTube channel and run Analytics Sync to populate verified metrics.
                  </p>
                </div>
              ) : (
                <div className="h-52 flex items-end gap-2 pt-4">
                  {data.performance_series.map((point) => {
                    const heightPct = Math.max(
                      8,
                      Math.round((point.views / maxViews) * 100)
                    );
                    return (
                      <div
                        key={point.date}
                        className="flex-1 flex flex-col items-center gap-1.5 group"
                      >
                        <div className="w-full bg-zinc-900 rounded-t-md h-40 flex items-end overflow-hidden">
                          <div
                            style={{ height: `${heightPct}%` }}
                            title={`${point.date}: ${point.views} views, ${point.engagement} engagement`}
                            className="w-full bg-gradient-to-t from-violet-600 to-violet-400 group-hover:from-rose-600 group-hover:to-violet-400 transition-all rounded-t-md"
                          />
                        </div>
                        <span className="text-[10px] font-mono text-zinc-500 truncate max-w-full">
                          {point.date.slice(5)}
                        </span>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Connected Accounts Card */}
            <div className="glass-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">
                  Connected Accounts
                </h2>
                <Link
                  href="/accounts"
                  className="text-xs text-violet-400 hover:text-violet-300"
                >
                  Manage
                </Link>
              </div>

              {data.accounts.length === 0 ? (
                <div className="rounded-lg border border-dashed border-zinc-800 p-6 text-center space-y-3">
                  <p className="text-xs text-zinc-400">
                    No social accounts connected to this workspace.
                  </p>
                  <Link
                    href="/accounts"
                    className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium"
                  >
                    <Plus className="w-3.5 h-3.5" />
                    Connect Account
                  </Link>
                </div>
              ) : (
                <div className="space-y-2.5">
                  {data.accounts.map((acc) => (
                    <div
                      key={acc.id}
                      className="flex items-center justify-between gap-3 p-3 rounded-lg bg-zinc-950 border border-zinc-800/80"
                    >
                      <div className="flex items-center gap-3 min-w-0">
                        <div className="w-9 h-9 rounded-lg bg-zinc-900 border border-zinc-800 flex items-center justify-center shrink-0">
                          <PlatformIcon platform={acc.platform} className="w-4 h-4" />
                        </div>
                        <div className="min-w-0">
                          <p className="text-xs font-medium text-white truncate">
                            {acc.account_name}
                          </p>
                          <p className="text-[11px] text-zinc-500 capitalize">
                            {acc.platform} {acc.is_mock ? "• Dev Mock" : ""}
                          </p>
                        </div>
                      </div>
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-medium border shrink-0 ${
                          acc.status === "connected"
                            ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                            : "bg-rose-500/10 text-rose-400 border-rose-500/20"
                        }`}
                      >
                        {acc.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Recent Publishing Activity & Upcoming Scheduled */}
          <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
            <div className="glass-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">
                  Recent Publishing Activity
                </h2>
                <Link
                  href="/published"
                  className="text-xs text-violet-400 hover:text-violet-300"
                >
                  View all
                </Link>
              </div>
              {data.recent_activity.length === 0 ? (
                <div className="py-8 text-center text-xs text-zinc-500">
                  No posts created yet.{" "}
                  <Link href="/compose" className="text-violet-400 underline">
                    Create your first post
                  </Link>
                </div>
              ) : (
                <div className="space-y-3">
                  {data.recent_activity.map((post) => (
                    <div
                      key={post.id}
                      className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800/80 space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-medium text-white truncate">
                          {post.title || post.base_caption || "Untitled post"}
                        </p>
                        <span className="px-2 py-0.5 rounded-full text-[10px] font-medium bg-zinc-900 border border-zinc-800 text-zinc-300 capitalize shrink-0">
                          {post.status.replace("_", " ")}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {post.targets.map((t) => (
                          <PlatformBadge key={t.id} platform={t.platform} />
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="glass-card p-6 space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="text-sm font-semibold text-white">
                  Upcoming Scheduled Posts
                </h2>
                <Link
                  href="/scheduled"
                  className="text-xs text-violet-400 hover:text-violet-300"
                >
                  View queue
                </Link>
              </div>
              {data.upcoming_scheduled.length === 0 ? (
                <div className="py-8 text-center text-xs text-zinc-500 flex flex-col items-center gap-2">
                  <CalendarClock className="w-6 h-6 text-zinc-600" />
                  <span>No upcoming scheduled posts.</span>
                </div>
              ) : (
                <div className="space-y-3">
                  {data.upcoming_scheduled.map((post) => (
                    <div
                      key={post.id}
                      className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800/80 space-y-2"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <p className="text-xs font-medium text-white truncate">
                          {post.title || post.base_caption || "Scheduled post"}
                        </p>
                        <span className="text-[11px] font-mono text-violet-400 shrink-0">
                          {post.scheduled_at
                            ? new Date(post.scheduled_at).toLocaleString()
                            : "—"}
                        </span>
                      </div>
                      <div className="flex flex-wrap gap-1.5">
                        {post.targets.map((t) => (
                          <PlatformBadge key={t.id} platform={t.platform} />
                        ))}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}

