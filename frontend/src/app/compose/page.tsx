"use client";

import React, { useEffect, useState } from "react";
import {
  Upload,
  Sparkles,
  Hash,
  Send,
  Clock,
  Save,
  CheckCircle2,
  AlertCircle,
  AlertTriangle,
  Loader2,
  Image as ImageIcon,
  Film,
  X,
  FolderOpen,
  ExternalLink,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformBadge, PlatformIcon } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError, resolveMediaUrl } from "@/lib/api";
import {
  MediaItem,
  Platform,
  Post,
  SocialAccount,
  TargetValidationIssue,
} from "@/types";

interface TargetDraft {
  social_account_id: string;
  custom_caption: string;
  custom_title: string;
  custom_description: string;
  privacy_status: "public" | "unlisted" | "private";
  category_id: string;
  post_type: "feed" | "reel";
}

export default function ComposePage() {
  const { user, currentWorkspace } = useAuth();
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [libraryMedia, setLibraryMedia] = useState<MediaItem[]>([]);
  const [selectedMedia, setSelectedMedia] = useState<MediaItem[]>([]);
  const [thumbnailMedia, setThumbnailMedia] = useState<MediaItem | null>(null);
  const [showLibraryModal, setShowLibraryModal] = useState(false);

  const [title, setTitle] = useState("");
  const [baseCaption, setBaseCaption] = useState("");
  const [hashtagInput, setHashtagInput] = useState("");
  const [hashtags, setHashtags] = useState<string[]>([]);

  const [selectedAccountIds, setSelectedAccountIds] = useState<string[]>([]);
  const [targetConfigs, setTargetConfigs] = useState<Record<string, TargetDraft>>({});
  const [activePreviewTab, setActivePreviewTab] = useState<Platform>("facebook");

  const [scheduledLocal, setScheduledLocal] = useState("");
  const [uploading, setUploading] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState("");
  const [resultPost, setResultPost] = useState<Post | null>(null);
  const [validations, setValidations] = useState<TargetValidationIssue[]>([]);

  useEffect(() => {
    if (!currentWorkspace) return;
    Promise.all([
      apiRequest<SocialAccount[]>("/api/accounts"),
      apiRequest<MediaItem[]>("/api/media"),
    ])
      .then(([accs, meds]) => {
        setAccounts(accs);
        setLibraryMedia(meds);
      })
      .catch(() => {});
  }, [currentWorkspace?.id]);

  // Run backend validation whenever selection/content changes
  useEffect(() => {
    if (selectedAccountIds.length === 0) {
      setValidations([]);
      return;
    }
    const timer = setTimeout(() => {
      const targets = selectedAccountIds.map((id) => {
        const cfg = targetConfigs[id];
        return {
          social_account_id: id,
          custom_caption: cfg?.custom_caption || undefined,
          custom_title: cfg?.custom_title || title || undefined,
          custom_description: cfg?.custom_description || undefined,
          platform_config: {
            privacy_status: cfg?.privacy_status || "private",
            category_id: cfg?.category_id || "22",
            post_type: cfg?.post_type || "feed",
            tags: hashtags,
          },
        };
      });
      apiRequest<TargetValidationIssue[]>("/api/posts/validate", {
        method: "POST",
        body: JSON.stringify({
          base_caption: baseCaption,
          hashtags,
          media_ids: selectedMedia.map((m) => m.id),
          targets,
        }),
      })
        .then(setValidations)
        .catch(() => {});
    }, 300);
    return () => clearTimeout(timer);
  }, [
    selectedAccountIds,
    baseCaption,
    title,
    hashtags,
    selectedMedia,
    targetConfigs,
  ]);

  const toggleAccount = (acc: SocialAccount) => {
    setSelectedAccountIds((prev) => {
      if (prev.includes(acc.id)) {
        return prev.filter((id) => id !== acc.id);
      }
      setActivePreviewTab(acc.platform);
      return [...prev, acc.id];
    });
    setTargetConfigs((prev) => {
      if (prev[acc.id]) return prev;
      return {
        ...prev,
        [acc.id]: {
          social_account_id: acc.id,
          custom_caption: "",
          custom_title: "",
          custom_description: "",
          privacy_status: "private",
          category_id: "22",
          post_type: "feed",
        },
      };
    });
  };

  const updateTargetConfig = (id: string, patch: Partial<TargetDraft>) => {
    setTargetConfigs((prev) => ({
      ...prev,
      [id]: {
        ...(prev[id] || {
          social_account_id: id,
          custom_caption: "",
          custom_title: "",
          custom_description: "",
          privacy_status: "private",
          category_id: "22",
          post_type: "feed",
        }),
        ...patch,
      },
    }));
  };

  const handleFileUpload = async (
    files: FileList | null,
    asThumbnail = false
  ) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setError("");
    try {
      const form = new FormData();
      form.append("file", files[0]);
      const item = await apiRequest<MediaItem>("/api/media/upload", {
        method: "POST",
        body: form,
      });
      setLibraryMedia((prev) => [item, ...prev]);
      if (asThumbnail) {
        setThumbnailMedia(item);
      } else {
        setSelectedMedia((prev) => [...prev, item]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Media upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const addHashtag = () => {
    const cleaned = hashtagInput.trim().replace(/^#+/, "");
    if (!cleaned) return;
    if (!hashtags.includes(cleaned)) {
      setHashtags((prev) => [...prev, cleaned]);
    }
    setHashtagInput("");
  };

  const submitPost = async (action: "draft" | "schedule" | "publish_now") => {
    setError("");
    setResultPost(null);
    if (action !== "draft" && selectedAccountIds.length === 0) {
      setError("Please select at least one social media account.");
      return;
    }
    if (action === "schedule" && !scheduledLocal) {
      setError("Please select a date and time for scheduling.");
      return;
    }

    setSubmitting(true);
    try {
      const mediaPayload = [
        ...selectedMedia.map((m, i) => ({
          media_id: m.id,
          display_order: i,
          role: "primary",
        })),
        ...(thumbnailMedia
          ? [
              {
                media_id: thumbnailMedia.id,
                display_order: selectedMedia.length,
                role: "thumbnail",
              },
            ]
          : []),
      ];

      const targetsPayload = selectedAccountIds.map((id) => {
        const cfg = targetConfigs[id];
        return {
          social_account_id: id,
          custom_caption: cfg?.custom_caption || null,
          custom_title: cfg?.custom_title || null,
          custom_description: cfg?.custom_description || null,
          platform_config: {
            privacy_status: cfg?.privacy_status || "private",
            category_id: cfg?.category_id || "22",
            post_type: cfg?.post_type || "feed",
            tags: hashtags,
          },
        };
      });

      const scheduledIso =
        action === "schedule" ? new Date(scheduledLocal).toISOString() : null;

      const created = await apiRequest<Post>("/api/posts", {
        method: "POST",
        body: JSON.stringify({
          title: title || null,
          base_caption: baseCaption,
          hashtags,
          action,
          scheduled_at: scheduledIso,
          timezone: user?.timezone || Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC",
          media: mediaPayload,
          targets: targetsPayload,
        }),
      });
      setResultPost(created);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save post.");
    } finally {
      setSubmitting(false);
    }
  };

  const selectedAccounts = accounts.filter((a) =>
    selectedAccountIds.includes(a.id)
  );
  const hasVideo = selectedMedia.some((m) => m.media_type === "video");
  const previewCaption = `${baseCaption}${
    hashtags.length > 0 ? "\n\n" + hashtags.map((h) => `#${h}`).join(" ") : ""
  }`;

  return (
    <AppShell
      title="Create Post"
      subtitle="Compose once, customize per platform, and publish or schedule everywhere"
    >
      <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
        {/* Left: Composer Controls */}
        <div className="xl:col-span-7 space-y-6">
          {error && (
            <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-start gap-2.5">
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
              <span>{error}</span>
            </div>
          )}

          {resultPost && (
            <div className="glass-card p-5 border-violet-500/40 bg-violet-500/5 space-y-3">
              <div className="flex items-center justify-between">
                <span className="text-sm font-semibold text-white flex items-center gap-2">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  Post {resultPost.status.replace("_", " ")}
                </span>
                <span className="text-xs font-mono text-zinc-400">
                  ID: {resultPost.id.slice(0, 8)}
                </span>
              </div>
              <div className="space-y-2">
                {resultPost.targets.map((t) => (
                  <div
                    key={t.id}
                    className="flex items-center justify-between gap-3 p-3 rounded-lg bg-zinc-950 border border-zinc-800 text-xs"
                  >
                    <div className="flex items-center gap-2 min-w-0">
                      <PlatformBadge platform={t.platform} />
                      <span className="text-zinc-300 truncate">
                        {t.account_name}
                      </span>
                    </div>
                    <div className="flex items-center gap-2 shrink-0">
                      <span
                        className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                          t.status === "published"
                            ? "bg-emerald-500/10 text-emerald-400"
                            : t.status === "failed"
                            ? "bg-rose-500/10 text-rose-400"
                            : "bg-amber-500/10 text-amber-400"
                        }`}
                      >
                        {t.status}
                      </span>
                      {t.platform_post_url && (
                        <a
                          href={t.platform_post_url}
                          target="_blank"
                          rel="noreferrer"
                          className="text-violet-400 hover:text-violet-300 inline-flex items-center gap-1"
                        >
                          View <ExternalLink className="w-3 h-3" />
                        </a>
                      )}
                    </div>
                  </div>
                ))}
                {resultPost.targets.some((t) => t.error_message) && (
                  <div className="text-xs text-rose-400 space-y-1">
                    {resultPost.targets
                      .filter((t) => t.error_message)
                      .map((t) => (
                        <p key={t.id}>
                          • {t.platform}: {t.error_message}
                        </p>
                      ))}
                  </div>
                )}
              </div>
            </div>
          )}

          {/* 1. Target Accounts */}
          <div className="glass-card p-5 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                1. Select Target Accounts
              </h2>
              <span className="text-xs text-zinc-500">
                {selectedAccountIds.length} selected
              </span>
            </div>
            {accounts.length === 0 ? (
              <p className="text-xs text-zinc-400">
                No social accounts connected yet. Visit{" "}
                <a href="/accounts" className="text-violet-400 underline">
                  Connected Accounts
                </a>{" "}
                to link Facebook, Instagram, or YouTube.
              </p>
            ) : (
              <div className="flex flex-wrap gap-2.5">
                {accounts.map((acc) => {
                  const active = selectedAccountIds.includes(acc.id);
                  return (
                    <button
                      key={acc.id}
                      type="button"
                      onClick={() => toggleAccount(acc)}
                      className={`flex items-center gap-2 px-3 py-2 rounded-lg border text-xs font-medium transition-all ${
                        active
                          ? "bg-violet-600/20 border-violet-500 text-white"
                          : "bg-zinc-950 border-zinc-800 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200"
                      }`}
                    >
                      <PlatformIcon platform={acc.platform} className="w-4 h-4" />
                      <span>{acc.account_name}</span>
                    </button>
                  );
                })}
              </div>
            )}
          </div>

          {/* 2. Media Upload & Library */}
          <div className="glass-card p-5 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white">
                2. Media (Images &amp; Videos)
              </h2>
              <button
                type="button"
                onClick={() => setShowLibraryModal(true)}
                className="inline-flex items-center gap-1.5 text-xs text-violet-400 hover:text-violet-300"
              >
                <FolderOpen className="w-3.5 h-3.5" />
                Reuse from Media Library
              </button>
            </div>

            <label
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                handleFileUpload(e.dataTransfer.files);
              }}
              className="flex flex-col items-center justify-center border-2 border-dashed border-zinc-800 hover:border-violet-500/60 rounded-xl p-6 cursor-pointer transition-colors bg-zinc-950/60"
            >
              <input
                type="file"
                accept="image/*,video/*"
                className="hidden"
                onChange={(e) => handleFileUpload(e.target.files)}
              />
              {uploading ? (
                <Loader2 className="w-6 h-6 animate-spin text-violet-500" />
              ) : (
                <Upload className="w-6 h-6 text-zinc-500 mb-2" />
              )}
              <p className="text-xs font-medium text-zinc-300">
                Drag and drop image or video, or click to browse
              </p>
              <p className="text-[11px] text-zinc-500 mt-1">
                Supports MP4, MOV, WEBM, JPG, PNG, WEBP, GIF
              </p>
            </label>

            {selectedMedia.length > 0 && (
              <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                {selectedMedia.map((m) => (
                  <div
                    key={m.id}
                    className="relative rounded-lg overflow-hidden border border-zinc-800 bg-zinc-950 aspect-video group"
                  >
                    {m.media_type === "image" ? (
                      <img
                        src={resolveMediaUrl(m.url)}
                        alt={m.original_filename}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <video
                        src={resolveMediaUrl(m.url)}
                        className="w-full h-full object-cover"
                        controls
                      />
                    )}
                    <button
                      type="button"
                      onClick={() =>
                        setSelectedMedia((prev) =>
                          prev.filter((item) => item.id !== m.id)
                        )
                      }
                      className="absolute top-1.5 right-1.5 p-1 rounded-full bg-black/80 text-white hover:bg-rose-600"
                    >
                      <X className="w-3.5 h-3.5" />
                    </button>
                  </div>
                ))}
              </div>
            )}

            {/* Video Thumbnail Support */}
            {hasVideo && (
              <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 flex items-center justify-between gap-3">
                <div className="flex items-center gap-2.5 min-w-0">
                  <ImageIcon className="w-4 h-4 text-violet-400 shrink-0" />
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-zinc-200">
                      Custom Video Thumbnail (YouTube)
                    </p>
                    <p className="text-[11px] text-zinc-500 truncate">
                      {thumbnailMedia
                        ? thumbnailMedia.original_filename
                        : "Optional JPG/PNG thumbnail for video uploads"}
                    </p>
                  </div>
                </div>
                <label className="px-3 py-1.5 rounded-lg bg-zinc-900 border border-zinc-700 hover:border-zinc-600 text-xs text-zinc-200 cursor-pointer shrink-0">
                  Upload
                  <input
                    type="file"
                    accept="image/jpeg,image/png"
                    className="hidden"
                    onChange={(e) => handleFileUpload(e.target.files, true)}
                  />
                </label>
              </div>
            )}
          </div>

          {/* 3. Common Caption & Hashtags */}
          <div className="glass-card p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">
              3. Content &amp; Hashtags
            </h2>

            <div className="space-y-1.5">
              <label className="text-xs font-medium text-zinc-400 block">
                Post Title (used for YouTube title &amp; internal label)
              </label>
              <input
                type="text"
                value={title}
                onChange={(e) => setTitle(e.target.value)}
                placeholder="e.g. Behind the scenes of our new studio launch"
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2 text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500"
              />
            </div>

            <div className="space-y-1.5">
              <div className="flex items-center justify-between">
                <label className="text-xs font-medium text-zinc-400">
                  Common Caption
                </label>
                <span className="text-[11px] font-mono text-zinc-500">
                  {baseCaption.length} chars
                </span>
              </div>
              <textarea
                rows={4}
                value={baseCaption}
                onChange={(e) => setBaseCaption(e.target.value)}
                placeholder="Write your main caption here. You can override it per platform below..."
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2.5 text-sm text-white placeholder:text-zinc-600 focus:outline-none focus:border-violet-500"
              />
            </div>

            {/* Hashtag Editor */}
            <div className="space-y-2">
              <label className="text-xs font-medium text-zinc-400 block">
                Hashtags
              </label>
              <div className="flex gap-2">
                <div className="relative flex-1">
                  <Hash className="w-3.5 h-3.5 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
                  <input
                    type="text"
                    value={hashtagInput}
                    onChange={(e) => setHashtagInput(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        e.preventDefault();
                        addHashtag();
                      }
                    }}
                    placeholder="Add hashtag and press Enter"
                    className="w-full bg-zinc-950 border border-zinc-800 rounded-lg pl-8 pr-3 py-2 text-xs text-white"
                  />
                </div>
                <button
                  type="button"
                  onClick={addHashtag}
                  className="px-3.5 py-2 rounded-lg bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-xs text-zinc-200"
                >
                  Add
                </button>
              </div>
              {hashtags.length > 0 && (
                <div className="flex flex-wrap gap-1.5">
                  {hashtags.map((tag) => (
                    <span
                      key={tag}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-full bg-violet-500/15 border border-violet-500/30 text-violet-300 text-xs"
                    >
                      #{tag}
                      <button
                        type="button"
                        onClick={() =>
                          setHashtags((prev) => prev.filter((t) => t !== tag))
                        }
                      >
                        <X className="w-3 h-3" />
                      </button>
                    </span>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* 4. Per-Platform Overrides */}
          {selectedAccounts.length > 0 && (
            <div className="glass-card p-5 space-y-4">
              <h2 className="text-sm font-semibold text-white">
                4. Platform-Specific Customization &amp; Validation
              </h2>
              <div className="space-y-4">
                {selectedAccounts.map((acc) => {
                  const cfg = targetConfigs[acc.id];
                  const val = validations.find(
                    (v) => v.social_account_id === acc.id
                  );
                  return (
                    <div
                      key={acc.id}
                      className="p-4 rounded-xl bg-zinc-950 border border-zinc-800 space-y-3"
                    >
                      <div className="flex items-center justify-between">
                        <div className="flex items-center gap-2">
                          <PlatformBadge platform={acc.platform} />
                          <span className="text-xs font-medium text-white">
                            {acc.account_name}
                          </span>
                        </div>
                        {val && (
                          <span
                            className={`text-[11px] font-medium ${
                              val.valid ? "text-emerald-400" : "text-rose-400"
                            }`}
                          >
                            {val.valid ? "Ready" : "Needs fixes"}
                          </span>
                        )}
                      </div>

                      {val && val.errors.length > 0 && (
                        <div className="p-2.5 rounded-lg bg-rose-500/10 border border-rose-500/20 text-xs text-rose-300 space-y-1">
                          {val.errors.map((e, i) => (
                            <p key={i}>• {e}</p>
                          ))}
                        </div>
                      )}
                      {val && val.warnings.length > 0 && (
                        <div className="p-2.5 rounded-lg bg-amber-500/10 border border-amber-500/20 text-xs text-amber-300 flex items-start gap-2">
                          <AlertTriangle className="w-3.5 h-3.5 shrink-0 mt-0.5" />
                          <div>
                            {val.warnings.map((w, i) => (
                              <p key={i}>{w}</p>
                            ))}
                          </div>
                        </div>
                      )}

                      {acc.platform === "youtube" && (
                        <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                          <input
                            type="text"
                            value={cfg?.custom_title || ""}
                            onChange={(e) =>
                              updateTargetConfig(acc.id, {
                                custom_title: e.target.value,
                              })
                            }
                            placeholder="YouTube Video Title (override)"
                            className="bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
                          />
                          <select
                            value={cfg?.privacy_status || "private"}
                            onChange={(e) =>
                              updateTargetConfig(acc.id, {
                                privacy_status: e.target.value as
                                  | "public"
                                  | "unlisted"
                                  | "private",
                              })
                            }
                            className="bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
                          >
                            <option value="private">Privacy: Private</option>
                            <option value="unlisted">Privacy: Unlisted</option>
                            <option value="public">Privacy: Public</option>
                          </select>
                        </div>
                      )}

                      {acc.platform === "facebook" && (
                        <select
                          value={cfg?.post_type || "feed"}
                          onChange={(e) =>
                            updateTargetConfig(acc.id, {
                              post_type: e.target.value as "feed" | "reel",
                            })
                          }
                          className="bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
                        >
                          <option value="feed">Facebook Page Post / Video</option>
                          <option value="reel">Facebook Reel (Video only)</option>
                        </select>
                      )}

                      <textarea
                        rows={2}
                        value={cfg?.custom_caption || ""}
                        onChange={(e) =>
                          updateTargetConfig(acc.id, {
                            custom_caption: e.target.value,
                          })
                        }
                        placeholder={`Custom ${acc.platform} caption (leave blank to use common caption)`}
                        className="w-full bg-zinc-900 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white placeholder:text-zinc-600"
                      />
                    </div>
                  );
                })}
              </div>
            </div>
          )}

          {/* 5. Schedule & Actions */}
          <div className="glass-card p-5 space-y-4">
            <h2 className="text-sm font-semibold text-white">
              5. Publish or Schedule
            </h2>
            <div className="flex flex-col sm:flex-row sm:items-center gap-3">
              <div className="flex-1">
                <label className="text-[11px] text-zinc-400 block mb-1">
                  Schedule Date &amp; Time ({user?.timezone || "Local"})
                </label>
                <input
                  type="datetime-local"
                  value={scheduledLocal}
                  onChange={(e) => setScheduledLocal(e.target.value)}
                  className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
                />
              </div>
              <div className="flex flex-wrap items-center gap-2 sm:pt-4">
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => submitPost("draft")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-lg border border-zinc-800 bg-zinc-950 hover:bg-zinc-900 text-xs font-medium text-zinc-200"
                >
                  <Save className="w-3.5 h-3.5" />
                  Save Draft
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => submitPost("schedule")}
                  className="inline-flex items-center gap-1.5 px-3.5 py-2.5 rounded-lg border border-violet-500/40 bg-violet-600/15 hover:bg-violet-600/25 text-xs font-medium text-violet-300"
                >
                  <Clock className="w-3.5 h-3.5" />
                  Schedule Later
                </button>
                <button
                  type="button"
                  disabled={submitting}
                  onClick={() => submitPost("publish_now")}
                  className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs font-medium text-white shadow-lg shadow-violet-600/25"
                >
                  {submitting ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Send className="w-3.5 h-3.5" />
                  )}
                  Publish Now
                </button>
              </div>
            </div>
          </div>
        </div>

        {/* Right: Live Platform Previews */}
        <div className="xl:col-span-5">
          <div className="glass-card p-5 space-y-4 sticky top-24">
            <div className="flex items-center justify-between">
              <h2 className="text-sm font-semibold text-white flex items-center gap-2">
                <Sparkles className="w-4 h-4 text-violet-400" />
                Live Platform Preview
              </h2>
              <div className="flex gap-1 bg-zinc-950 p-1 rounded-lg border border-zinc-800">
                {(["facebook", "instagram", "youtube"] as Platform[]).map(
                  (plat) => (
                    <button
                      key={plat}
                      type="button"
                      onClick={() => setActivePreviewTab(plat)}
                      className={`px-2.5 py-1 rounded-md text-xs capitalize transition-colors ${
                        activePreviewTab === plat
                          ? "bg-violet-600 text-white"
                          : "text-zinc-400 hover:text-white"
                      }`}
                    >
                      {plat}
                    </button>
                  )
                )}
              </div>
            </div>

            {/* Preview Card */}
            <div className="rounded-xl border border-zinc-800 bg-zinc-950 overflow-hidden">
              <div className="p-3.5 border-b border-zinc-800/80 flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-full bg-zinc-900 border border-zinc-800 flex items-center justify-center">
                  <PlatformIcon platform={activePreviewTab} className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-xs font-semibold text-white">
                    {selectedAccounts.find((a) => a.platform === activePreviewTab)
                      ?.account_name || `${activePreviewTab} Preview`}
                  </p>
                  <p className="text-[10px] text-zinc-500">Just now • Public</p>
                </div>
              </div>

              {selectedMedia[0] ? (
                <div className="bg-black aspect-video flex items-center justify-center">
                  {selectedMedia[0].media_type === "image" ? (
                    <img
                      src={resolveMediaUrl(selectedMedia[0].url)}
                      alt="Preview"
                      className="max-h-72 object-contain"
                    />
                  ) : (
                    <video
                      src={resolveMediaUrl(selectedMedia[0].url)}
                      controls
                      className="max-h-72 w-full"
                    />
                  )}
                </div>
              ) : (
                <div className="h-44 flex flex-col items-center justify-center text-zinc-600 bg-black/50 gap-1.5">
                  <Film className="w-6 h-6" />
                  <span className="text-xs">Media preview appears here</span>
                </div>
              )}

              <div className="p-4 space-y-2">
                {activePreviewTab === "youtube" && (
                  <p className="text-sm font-semibold text-white">
                    {title || "Your YouTube Video Title"}
                  </p>
                )}
                <p className="text-xs text-zinc-300 whitespace-pre-wrap break-words">
                  {previewCaption.trim() ||
                    "Your caption and hashtags will appear here..."}
                </p>
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Media Library Reuse Modal */}
      {showLibraryModal && (
        <div className="fixed inset-0 z-50 bg-black/80 backdrop-blur-sm flex items-center justify-center p-4">
          <div className="glass-card w-full max-w-2xl p-6 space-y-4 max-h-[80vh] flex flex-col">
            <div className="flex items-center justify-between">
              <h3 className="text-sm font-semibold text-white">
                Select from Media Library
              </h3>
              <button
                onClick={() => setShowLibraryModal(false)}
                className="text-zinc-400 hover:text-white"
              >
                <X className="w-4 h-4" />
              </button>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 overflow-y-auto">
              {libraryMedia.map((m) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => {
                    if (!selectedMedia.some((x) => x.id === m.id)) {
                      setSelectedMedia((prev) => [...prev, m]);
                    }
                    setShowLibraryModal(false);
                  }}
                  className="text-left rounded-lg overflow-hidden border border-zinc-800 hover:border-violet-500 bg-zinc-950"
                >
                  <div className="aspect-video bg-black flex items-center justify-center">
                    {m.media_type === "image" ? (
                      <img
                        src={resolveMediaUrl(m.url)}
                        alt={m.original_filename}
                        className="w-full h-full object-cover"
                      />
                    ) : (
                      <Film className="w-6 h-6 text-zinc-500" />
                    )}
                  </div>
                  <p className="p-2 text-[11px] text-zinc-300 truncate">
                    {m.original_filename}
                  </p>
                </button>
              ))}
              {libraryMedia.length === 0 && (
                <p className="col-span-full text-center py-8 text-xs text-zinc-500">
                  No uploaded media in your library yet.
                </p>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}

