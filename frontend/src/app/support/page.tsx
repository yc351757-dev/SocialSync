"use client";

import React from "react";
import { HelpCircle, ShieldCheck, BookOpen, ExternalLink } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { API_BASE } from "@/lib/api";

export default function SupportPage() {
  return (
    <AppShell
      title="Help & Support"
      subtitle="Platform API requirements, OAuth setup checklists, and developer documentation"
    >
      <div className="space-y-6 max-w-4xl">
        <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
          <div className="glass-card p-5 space-y-2.5">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <ShieldCheck className="w-4 h-4 text-violet-400" />
              Meta App Review &amp; Permissions
            </h2>
            <p className="text-xs text-zinc-400 leading-relaxed">
              Live Facebook Page and Instagram Professional publishing requires Meta App credentials (META_APP_ID, META_APP_SECRET) and approved scopes: <code className="text-zinc-300">pages_manage_posts</code>, <code className="text-zinc-300">pages_read_engagement</code>, <code className="text-zinc-300">instagram_basic</code>, and <code className="text-zinc-300">instagram_content_publish</code>.
            </p>
          </div>

          <div className="glass-card p-5 space-y-2.5">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <BookOpen className="w-4 h-4 text-rose-400" />
              YouTube Data API v3 Quota
            </h2>
            <p className="text-xs text-zinc-400 leading-relaxed">
              YouTube video uploads require Google OAuth 2.0 credentials (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET) and consume ~1,600 quota units per upload. Unverified OAuth apps restrict uploaded videos to Private until audited by Google.
            </p>
          </div>
        </div>

        <div className="glass-card p-6 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <HelpCircle className="w-4 h-4 text-violet-400" />
            Platform Media &amp; Caption Specifications
          </h2>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 text-xs text-zinc-400">
            <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1">
              <p className="font-semibold text-white">Facebook Pages</p>
              <p>• Text, image, video, or Reels</p>
              <p>• Caption limit: 63,206 chars</p>
            </div>
            <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1">
              <p className="font-semibold text-white">Instagram Professional</p>
              <p>• Image or Video (Reels) required</p>
              <p>• Public HTTPS URL required (S3/Cloudinary)</p>
              <p>• Max 2,200 chars &amp; 30 hashtags</p>
            </div>
            <div className="p-3.5 rounded-lg bg-zinc-950 border border-zinc-800 space-y-1">
              <p className="font-semibold text-white">YouTube Channels</p>
              <p>• Video file required + Title (&le; 100 chars)</p>
              <p>• Description &le; 5,000 chars</p>
              <p>• Optional custom JPG/PNG thumbnail</p>
            </div>
          </div>
        </div>

        <div className="glass-card p-5 flex items-center justify-between">
          <div>
            <p className="text-sm font-semibold text-white">
              FastAPI Interactive Swagger Documentation
            </p>
            <p className="text-xs text-zinc-400">
              Explore and test all backend REST endpoints directly.
            </p>
          </div>
          <a
            href={`${API_BASE}/docs`}
            target="_blank"
            rel="noreferrer"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-xs font-medium"
          >
            Open Swagger UI <ExternalLink className="w-3.5 h-3.5" />
          </a>
        </div>
      </div>
    </AppShell>
  );
}

