"use client";

import React, { useEffect, useState } from "react";
import {
  CheckCircle2,
  ExternalLink,
  RotateCcw,
  Loader2,
  AlertCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import { Post, PublishingLog } from "@/types";

export default function PublishedPostsPage() {
  const { currentWorkspace } = useAuth();
  const [posts, setPosts] = useState<Post[]>([]);
  const [logs, setLogs] = useState<PublishingLog[]>([]);
  const [tab, setTab] = useState<"posts" | "logs">("posts");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadData = async () => {
    if (!currentWorkspace) return;
    setLoading(true);
    try {
      const [allPosts, allLogs] = await Promise.all([
        apiRequest<Post[]>("/api/posts"),
        apiRequest<PublishingLog[]>("/api/publishing/logs"),
      ]);
      setPosts(
        allPosts.filter((p) =>
          ["published", "partially_published", "failed", "draft"].includes(p.status)
        )
      );
      setLogs(allLogs);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load posts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id]);

  const retryTarget = async (targetId: string) => {
    try {
      const updated = await apiRequest<Post>(
        `/api/publishing/targets/${targetId}/retry`,
        { method: "POST" }
      );
      setPosts((prev) => prev.map((p) => (p.id === updated.id ? updated : p)));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Retry failed.");
    }
  };

  return (
    <AppShell
      title="Published Posts"
      subtitle="Track publishing results per platform, inspect logs, and retry failed targets"
    >
      <div className="space-y-5">
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        <div className="flex gap-1 bg-zinc-950 p-1 rounded-lg border border-zinc-800 w-fit">
          <button
            onClick={() => setTab("posts")}
            className={`px-3.5 py-1.5 rounded-md text-xs font-medium ${
              tab === "posts"
                ? "bg-violet-600 text-white"
                : "text-zinc-400 hover:text-white"
            }`}
          >
            Posts &amp; Drafts ({posts.length})
          </button>
          <button
            onClick={() => setTab("logs")}
            className={`px-3.5 py-1.5 rounded-md text-xs font-medium ${
              tab === "logs"
                ? "bg-violet-600 text-white"
                : "text-zinc-400 hover:text-white"
            }`}
          >
            Publishing Logs ({logs.length})
          </button>
        </div>

        {loading ? (
          <div className="py-20 flex items-center justify-center text-zinc-400 text-xs gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading publishing history...
          </div>
        ) : tab === "posts" ? (
          posts.length === 0 ? (
            <div className="glass-card p-12 text-center text-xs text-zinc-500">
              No published posts or drafts yet.
            </div>
          ) : (
            <div className="space-y-4">
              {posts.map((post) => (
                <div key={post.id} className="glass-card p-5 space-y-3">
                  <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                    <div className="min-w-0">
                      <h3 className="text-sm font-semibold text-white truncate">
                        {post.title || post.base_caption || "Untitled Post"}
                      </h3>
                      <p className="text-xs text-zinc-500">
                        {new Date(post.updated_at).toLocaleString()}
                      </p>
                    </div>
                    <span className="px-2.5 py-1 rounded-full text-[11px] font-medium bg-zinc-900 border border-zinc-800 text-zinc-300 capitalize w-fit">
                      {post.status.replace("_", " ")}
                    </span>
                  </div>

                  <div className="space-y-2">
                    {post.targets.map((t) => (
                      <div
                        key={t.id}
                        className="p-3 rounded-lg bg-zinc-950 border border-zinc-800 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                      >
                        <div className="flex items-center gap-2.5 min-w-0">
                          <PlatformBadge platform={t.platform} />
                          <span className="text-zinc-300 truncate">
                            {t.account_name}
                          </span>
                          {t.error_message && (
                            <span className="text-rose-400 truncate">
                              — {t.error_message}
                            </span>
                          )}
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <span
                            className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full text-[10px] font-medium ${
                              t.status === "published"
                                ? "bg-emerald-500/10 text-emerald-400"
                                : t.status === "failed"
                                ? "bg-rose-500/10 text-rose-400"
                                : "bg-zinc-800 text-zinc-300"
                            }`}
                          >
                            {t.status === "published" && (
                              <CheckCircle2 className="w-3 h-3" />
                            )}
                            {t.status}
                          </span>
                          {t.platform_post_url && (
                            <a
                              href={t.platform_post_url}
                              target="_blank"
                              rel="noreferrer"
                              className="text-violet-400 hover:text-violet-300 inline-flex items-center gap-1"
                            >
                              Open <ExternalLink className="w-3 h-3" />
                            </a>
                          )}
                          {t.status === "failed" && (
                            <button
                              onClick={() => retryTarget(t.id)}
                              className="inline-flex items-center gap-1 px-2.5 py-1 rounded bg-zinc-900 border border-zinc-700 hover:border-violet-500 text-zinc-200"
                            >
                              <RotateCcw className="w-3 h-3" /> Retry
                            </button>
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )
        ) : (
          <div className="glass-card divide-y divide-zinc-800/80">
            {logs.length === 0 ? (
              <div className="p-8 text-center text-xs text-zinc-500">
                No publishing logs recorded yet.
              </div>
            ) : (
              logs.map((log) => (
                <div key={log.id} className="p-4 text-xs flex items-start justify-between gap-4">
                  <div className="space-y-1">
                    <div className="flex items-center gap-2">
                      <span
                        className={`px-1.5 py-0.5 rounded text-[10px] font-mono uppercase ${
                          log.level === "error"
                            ? "bg-rose-500/15 text-rose-400"
                            : "bg-violet-500/15 text-violet-300"
                        }`}
                      >
                        {log.event}
                      </span>
                      <span className="text-zinc-500 font-mono">
                        {new Date(log.created_at).toLocaleString()}
                      </span>
                    </div>
                    <p className="text-zinc-300">{log.message}</p>
                  </div>
                </div>
              ))
            )}
          </div>
        )}
      </div>
    </AppShell>
  );
}

