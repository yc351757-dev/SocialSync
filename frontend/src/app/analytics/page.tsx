"use client";

import React, { useEffect, useState } from "react";
import {
  RefreshCw,
  Loader2,
  AlertCircle,
  ExternalLink,
  Info,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import { AnalyticsOverview, Platform } from "@/types";

export default function AnalyticsPage() {
  const { currentWorkspace } = useAuth();
  const [data, setData] = useState<AnalyticsOverview | null>(null);
  const [days, setDays] = useState<7 | 30 | 90>(30);
  const [platform, setPlatform] = useState<"all" | Platform>("all");
  const [loading, setLoading] = useState(true);
  const [syncing, setSyncing] = useState(false);
  const [error, setError] = useState("");
  const [syncMsg, setSyncMsg] = useState("");

  const loadAnalytics = async () => {
    if (!currentWorkspace) return;
    setLoading(true);
    setError("");
    try {
      const params = new URLSearchParams({ days: String(days) });
      if (platform !== "all") params.set("platform", platform);
      const res = await apiRequest<AnalyticsOverview>(
        `/api/analytics/overview?${params.toString()}`
      );
      setData(res);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load analytics.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadAnalytics();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id, days, platform]);

  const handleSync = async () => {
    setSyncing(true);
    setError("");
    setSyncMsg("");
    try {
      const res = await apiRequest<{ synced_accounts: number; errors: string[] }>(
        "/api/analytics/sync",
        { method: "POST" }
      );
      setSyncMsg(
        `Synced ${res.synced_accounts} official account(s).` +
          (res.errors.length > 0 ? ` Warnings: ${res.errors.join("; ")}` : "")
      );
      await loadAnalytics();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Analytics sync failed.");
    } finally {
      setSyncing(false);
    }
  };

  const fmt = (v: number | null | undefined, suffix = "") =>
    v === null || v === undefined ? "Unavailable" : `${v.toLocaleString()}${suffix}`;

  return (
    <AppShell
      title="Analytics"
      subtitle="Official API performance metrics across Facebook, Instagram, and YouTube"
    >
      <div className="space-y-6">
        {/* Filters */}
        <div className="glass-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-2">
            <div className="flex bg-zinc-950 p-1 rounded-lg border border-zinc-800">
              {([7, 30, 90] as const).map((d) => (
                <button
                  key={d}
                  onClick={() => setDays(d)}
                  className={`px-3 py-1 rounded-md text-xs ${
                    days === d
                      ? "bg-violet-600 text-white"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {d}d
                </button>
              ))}
            </div>

            <select
              value={platform}
              onChange={(e) => setPlatform(e.target.value as "all" | Platform)}
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-xs text-zinc-200"
            >
              <option value="all">All Platforms</option>
              <option value="facebook">Facebook</option>
              <option value="instagram">Instagram</option>
              <option value="youtube">YouTube</option>
            </select>
          </div>

          <button
            onClick={handleSync}
            disabled={syncing}
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium self-start sm:self-auto"
          >
            <RefreshCw className={`w-3.5 h-3.5 ${syncing ? "animate-spin" : ""}`} />
            Sync Official API Metrics
          </button>
        </div>

        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {syncMsg && (
          <div className="p-4 rounded-xl bg-violet-500/10 border border-violet-500/30 text-violet-200 text-xs flex items-center gap-2">
            <Info className="w-4 h-4 shrink-0" />
            <span>{syncMsg}</span>
          </div>
        )}

        {loading ? (
          <div className="py-20 flex items-center justify-center text-zinc-400 text-xs gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading analytics...
          </div>
        ) : data ? (
          <>
            {/* Metrics Grid */}
            <div className="grid grid-cols-2 sm:grid-cols-4 gap-4">
              {[
                { label: "Views", val: fmt(data.total_views) },
                { label: "Likes", val: fmt(data.total_likes) },
                { label: "Comments", val: fmt(data.total_comments) },
                { label: "Shares", val: fmt(data.total_shares) },
                { label: "Followers", val: fmt(data.total_followers) },
                { label: "Reach", val: fmt(data.total_reach) },
                { label: "Impressions", val: fmt(data.total_impressions) },
                { label: "Engagement Rate", val: fmt(data.engagement_rate, "%") },
              ].map((m) => (
                <div key={m.label} className="glass-card p-4 space-y-1.5">
                  <span className="text-xs text-zinc-400">{m.label}</span>
                  <div
                    className={`text-xl font-semibold ${
                      m.val === "Unavailable" ? "text-zinc-500 text-base" : "text-white"
                    }`}
                  >
                    {m.val}
                  </div>
                </div>
              ))}
            </div>

            {!data.has_data && (
              <div className="glass-card p-6 border-zinc-800 text-xs text-zinc-400 flex items-start gap-3">
                <Info className="w-4 h-4 text-violet-400 shrink-0 mt-0.5" />
                <div>
                  <p className="font-medium text-zinc-200">
                    No official analytics snapshots recorded yet
                  </p>
                  <p className="mt-1">
                    SocialSync never fabricates metrics. Connect an authorized Facebook Page, Instagram Professional account, or YouTube channel and click &ldquo;Sync Official API Metrics&rdquo; to populate available data.
                  </p>
                </div>
              </div>
            )}

            {/* Platform Breakdown */}
            {data.platform_breakdown.length > 0 && (
              <div className="glass-card p-6 space-y-4">
                <h2 className="text-sm font-semibold text-white">
                  Platform Comparison
                </h2>
                <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
                  {data.platform_breakdown.map((pb) => (
                    <div
                      key={pb.platform}
                      className="p-4 rounded-xl bg-zinc-950 border border-zinc-800 space-y-2.5"
                    >
                      <PlatformBadge platform={pb.platform} />
                      <div className="grid grid-cols-2 gap-2 text-xs pt-1">
                        <div>
                          <span className="text-zinc-500 block">Views</span>
                          <span className="text-white font-medium">{fmt(pb.views)}</span>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">Followers</span>
                          <span className="text-white font-medium">{fmt(pb.followers)}</span>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">Reach</span>
                          <span className="text-white font-medium">{fmt(pb.reach)}</span>
                        </div>
                        <div>
                          <span className="text-zinc-500 block">Impressions</span>
                          <span className="text-white font-medium">{fmt(pb.impressions)}</span>
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            )}

            {/* Top Published Posts */}
            <div className="glass-card p-6 space-y-4">
              <h2 className="text-sm font-semibold text-white">
                Recent Published Posts Performance
              </h2>
              {data.top_posts.length === 0 ? (
                <p className="text-xs text-zinc-500">
                  No published posts recorded yet.
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-zinc-800 text-zinc-400">
                        <th className="pb-2.5 font-medium">Post</th>
                        <th className="pb-2.5 font-medium">Platform</th>
                        <th className="pb-2.5 font-medium">Views</th>
                        <th className="pb-2.5 font-medium">Likes</th>
                        <th className="pb-2.5 font-medium">Link</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-zinc-800/60">
                      {data.top_posts.map((tp, idx) => (
                        <tr key={`${tp.post_id}-${idx}`}>
                          <td className="py-3 text-white font-medium max-w-xs truncate">
                            {tp.title}
                          </td>
                          <td className="py-3">
                            <PlatformBadge platform={tp.platform} />
                          </td>
                          <td className="py-3 text-zinc-400">{fmt(tp.views)}</td>
                          <td className="py-3 text-zinc-400">{fmt(tp.likes)}</td>
                          <td className="py-3">
                            {tp.platform_post_url ? (
                              <a
                                href={tp.platform_post_url}
                                target="_blank"
                                rel="noreferrer"
                                className="text-violet-400 hover:text-violet-300 inline-flex items-center gap-1"
                              >
                                View <ExternalLink className="w-3 h-3" />
                              </a>
                            ) : (
                              <span className="text-zinc-600">—</span>
                            )}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </>
        ) : null}
      </div>
    </AppShell>
  );
}

