"use client";

import React, { useEffect, useState } from "react";
import {
  Clock,
  XCircle,
  Play,
  Loader2,
  CalendarClock,
  AlertCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import { Post } from "@/types";

export default function ScheduledPostsPage() {
  const { currentWorkspace } = useAuth();
  const [posts, setPosts] = useState<Post[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [rescheduleTarget, setRescheduleTarget] = useState<string | null>(null);
  const [newTime, setNewTime] = useState("");

  const loadScheduled = async () => {
    if (!currentWorkspace) return;
    setLoading(true);
    try {
      const data = await apiRequest<Post[]>("/api/scheduler/scheduled");
      setPosts(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load scheduled posts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadScheduled();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id]);

  const cancelPost = async (id: string) => {
    try {
      await apiRequest(`/api/scheduler/posts/${id}/cancel`, { method: "POST" });
      setPosts((prev) => prev.filter((p) => p.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to cancel post.");
    }
  };

  const publishNow = async (id: string) => {
    try {
      await apiRequest(`/api/publishing/posts/${id}/publish-now`, {
        method: "POST",
      });
      await loadScheduled();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to publish post.");
    }
  };

  const submitReschedule = async (id: string) => {
    if (!newTime) return;
    try {
      const updated = await apiRequest<Post>(
        `/api/scheduler/posts/${id}/reschedule`,
        {
          method: "PATCH",
          body: JSON.stringify({ scheduled_at: new Date(newTime).toISOString() }),
        }
      );
      setPosts((prev) => prev.map((p) => (p.id === id ? updated : p)));
      setRescheduleTarget(null);
      setNewTime("");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to reschedule post.");
    }
  };

  return (
    <AppShell
      title="Scheduled Posts"
      subtitle="Manage your upcoming scheduled queue, reschedule timestamps, or publish immediately"
    >
      <div className="space-y-4">
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div className="py-20 flex items-center justify-center text-zinc-400 text-xs gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading scheduled posts...
          </div>
        ) : posts.length === 0 ? (
          <div className="glass-card p-12 text-center space-y-2 text-zinc-500">
            <CalendarClock className="w-7 h-7 mx-auto text-zinc-600" />
            <p className="text-xs">No scheduled posts in the queue.</p>
          </div>
        ) : (
          <div className="space-y-3">
            {posts.map((post) => (
              <div
                key={post.id}
                className="glass-card p-5 flex flex-col lg:flex-row lg:items-center justify-between gap-4"
              >
                <div className="space-y-2 min-w-0">
                  <div className="flex items-center gap-2 text-xs text-violet-400 font-mono">
                    <Clock className="w-3.5 h-3.5" />
                    <span>
                      {post.scheduled_at
                        ? new Date(post.scheduled_at).toLocaleString()
                        : "Unscheduled"}
                    </span>
                  </div>
                  <h3 className="text-sm font-semibold text-white truncate">
                    {post.title || post.base_caption || "Untitled Scheduled Post"}
                  </h3>
                  <div className="flex flex-wrap gap-1.5">
                    {post.targets.map((t) => (
                      <PlatformBadge key={t.id} platform={t.platform} />
                    ))}
                  </div>
                </div>

                <div className="flex flex-wrap items-center gap-2 shrink-0">
                  {rescheduleTarget === post.id ? (
                    <div className="flex items-center gap-2">
                      <input
                        type="datetime-local"
                        value={newTime}
                        onChange={(e) => setNewTime(e.target.value)}
                        className="bg-zinc-950 border border-zinc-800 rounded-lg px-2.5 py-1.5 text-xs text-white"
                      />
                      <button
                        onClick={() => submitReschedule(post.id)}
                        className="px-3 py-1.5 rounded-lg bg-violet-600 text-xs text-white"
                      >
                        Save
                      </button>
                    </div>
                  ) : (
                    <button
                      onClick={() => setRescheduleTarget(post.id)}
                      className="px-3 py-1.5 rounded-lg border border-zinc-800 bg-zinc-950 hover:bg-zinc-900 text-xs text-zinc-200"
                    >
                      Reschedule
                    </button>
                  )}

                  <button
                    onClick={() => publishNow(post.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg bg-violet-600/20 border border-violet-500/30 hover:bg-violet-600/30 text-xs text-violet-300"
                  >
                    <Play className="w-3.5 h-3.5" />
                    Publish Now
                  </button>

                  <button
                    onClick={() => cancelPost(post.id)}
                    className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg border border-rose-500/30 text-xs text-rose-400 hover:bg-rose-500/10"
                  >
                    <XCircle className="w-3.5 h-3.5" />
                    Cancel
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </AppShell>
  );
}

