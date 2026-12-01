"use client";

import React, { useEffect, useState } from "react";
import {
  Search,
  Upload,
  Trash2,
  Film,
  Image as ImageIcon,
  Loader2,
  AlertCircle,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError, resolveMediaUrl } from "@/lib/api";
import { MediaItem } from "@/types";

export default function MediaLibraryPage() {
  const { currentWorkspace } = useAuth();
  const [items, setItems] = useState<MediaItem[]>([]);
  const [search, setSearch] = useState("");
  const [filterType, setFilterType] = useState<"all" | "image" | "video">("all");
  const [loading, setLoading] = useState(true);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState("");

  const fetchMedia = async () => {
    if (!currentWorkspace) return;
    setLoading(true);
    try {
      const params = new URLSearchParams();
      if (search.trim()) params.set("q", search.trim());
      if (filterType !== "all") params.set("media_type", filterType);
      const data = await apiRequest<MediaItem[]>(
        `/api/media${params.toString() ? `?${params.toString()}` : ""}`
      );
      setItems(data);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load media library.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchMedia();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id, filterType]);

  const handleUpload = async (files: FileList | null) => {
    if (!files || files.length === 0) return;
    setUploading(true);
    setError("");
    try {
      for (const file of Array.from(files)) {
        const form = new FormData();
        form.append("file", file);
        const created = await apiRequest<MediaItem>("/api/media/upload", {
          method: "POST",
          body: form,
        });
        setItems((prev) => [created, ...prev]);
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to upload file.");
    } finally {
      setUploading(false);
    }
  };

  const handleDelete = async (id: string) => {
    try {
      await apiRequest(`/api/media/${id}`, { method: "DELETE" });
      setItems((prev) => prev.filter((m) => m.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to delete media.");
    }
  };

  const formatBytes = (bytes: number) => {
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <AppShell
      title="Media Library"
      subtitle="Upload, organize, preview, and reuse images and videos across posts"
    >
      <div className="space-y-6">
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Toolbar */}
        <div className="glass-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-1 items-center gap-2">
            <div className="relative flex-1 max-w-sm">
              <Search className="w-4 h-4 text-zinc-500 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={search}
                onChange={(e) => setSearch(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && fetchMedia()}
                placeholder="Search filenames..."
                className="w-full bg-zinc-950 border border-zinc-800 rounded-lg pl-9 pr-3 py-2 text-xs text-white"
              />
            </div>
            <div className="flex bg-zinc-950 p-1 rounded-lg border border-zinc-800">
              {(["all", "image", "video"] as const).map((t) => (
                <button
                  key={t}
                  onClick={() => setFilterType(t)}
                  className={`px-3 py-1 rounded-md text-xs capitalize ${
                    filterType === t
                      ? "bg-violet-600 text-white"
                      : "text-zinc-400 hover:text-white"
                  }`}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          <label className="inline-flex items-center gap-2 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium cursor-pointer shrink-0">
            {uploading ? (
              <Loader2 className="w-4 h-4 animate-spin" />
            ) : (
              <Upload className="w-4 h-4" />
            )}
            Upload Media
            <input
              type="file"
              multiple
              accept="image/*,video/*"
              className="hidden"
              onChange={(e) => handleUpload(e.target.files)}
            />
          </label>
        </div>

        {/* Grid */}
        {loading ? (
          <div className="py-20 flex items-center justify-center text-zinc-400 text-xs gap-2">
            <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading media...
          </div>
        ) : items.length === 0 ? (
          <div className="glass-card p-12 text-center text-xs text-zinc-500">
            No media files found. Upload an image or video to get started.
          </div>
        ) : (
          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 gap-4">
            {items.map((m) => (
              <div
                key={m.id}
                className="glass-card overflow-hidden flex flex-col group"
              >
                <div className="aspect-video bg-black relative flex items-center justify-center">
                  {m.media_type === "image" ? (
                    <img
                      src={resolveMediaUrl(m.url)}
                      alt={m.original_filename}
                      className="w-full h-full object-cover"
                    />
                  ) : (
                    <video
                      src={resolveMediaUrl(m.url)}
                      controls
                      className="w-full h-full object-cover"
                    />
                  )}
                  <span className="absolute top-2 left-2 px-2 py-0.5 rounded bg-black/80 text-[10px] text-zinc-200 flex items-center gap-1">
                    {m.media_type === "image" ? (
                      <ImageIcon className="w-3 h-3 text-violet-400" />
                    ) : (
                      <Film className="w-3 h-3 text-rose-400" />
                    )}
                    {m.media_type}
                  </span>
                </div>
                <div className="p-3.5 flex items-center justify-between gap-2">
                  <div className="min-w-0">
                    <p className="text-xs font-medium text-white truncate">
                      {m.original_filename}
                    </p>
                    <p className="text-[11px] text-zinc-500">
                      {formatBytes(m.file_size_bytes)} •{" "}
                      {new Date(m.created_at).toLocaleDateString()}
                    </p>
                  </div>
                  <button
                    onClick={() => handleDelete(m.id)}
                    className="p-1.5 rounded-lg text-zinc-400 hover:text-rose-400 hover:bg-zinc-900"
                    title="Delete file"
                  >
                    <Trash2 className="w-4 h-4" />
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

