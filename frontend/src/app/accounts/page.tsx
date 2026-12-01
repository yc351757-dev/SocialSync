"use client";

import React, { useEffect, useState } from "react";
import {
  Link2,
  Trash2,
  AlertCircle,
  CheckCircle2,
  Loader2,
  Wrench,
  FlaskConical,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { PlatformIcon } from "@/components/ui/PlatformIcon";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import {
  IntegrationConfigStatus,
  Platform,
  SocialAccount,
} from "@/types";

export default function AccountsPage() {
  const { currentWorkspace } = useAuth();
  const [accounts, setAccounts] = useState<SocialAccount[]>([]);
  const [configStatus, setConfigStatus] =
    useState<IntegrationConfigStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [mockName, setMockName] = useState("");
  const [connecting, setConnecting] = useState<string | null>(null);

  const loadAll = async () => {
    if (!currentWorkspace) return;
    setLoading(true);
    try {
      const [accs, status] = await Promise.all([
        apiRequest<SocialAccount[]>("/api/accounts"),
        apiRequest<IntegrationConfigStatus>("/api/accounts/integration-status"),
      ]);
      setAccounts(accs);
      setConfigStatus(status);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load accounts.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const errParam = params.get("error");
    const connParam = params.get("connected");
    if (errParam) setError(errParam);
    if (connParam) setNotice(`Connected ${connParam} account(s) successfully.`);
    loadAll();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id]);

  const startOAuth = async (platform: Platform) => {
    setError("");
    setConnecting(platform);
    try {
      const res = await apiRequest<{ authorization_url: string }>(
        `/api/accounts/${platform}/oauth-url`
      );
      window.location.href = res.authorization_url;
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.message
          : `Failed to initiate ${platform} OAuth.`
      );
      setConnecting(null);
    }
  };

  const connectMock = async (platform: Platform) => {
    setError("");
    setNotice("");
    setConnecting(`mock-${platform}`);
    try {
      const acc = await apiRequest<SocialAccount>(
        `/api/accounts/${platform}/mock-connect`,
        {
          method: "POST",
          body: JSON.stringify({
            account_name: mockName.trim() || `Demo ${platform.toUpperCase()} Channel`,
          }),
        }
      );
      setAccounts((prev) => [acc, ...prev]);
      setMockName("");
      setNotice(
        `Connected ${acc.account_name}. Note: Dev Mock Mode does not publish to real ${platform} servers.`
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to connect mock account.");
    } finally {
      setConnecting(null);
    }
  };

  const disconnect = async (id: string) => {
    try {
      await apiRequest(`/api/accounts/${id}`, { method: "DELETE" });
      setAccounts((prev) => prev.filter((a) => a.id !== id));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to disconnect account.");
    }
  };

  const platforms: Array<{
    key: Platform;
    title: string;
    desc: string;
    configured: boolean;
    missing: string[];
  }> = [
    {
      key: "facebook",
      title: "Facebook Pages",
      desc: "Official Meta Graph API for Page posts, videos, Reels, and Page insights.",
      configured: configStatus?.facebook.configured ?? false,
      missing: configStatus?.facebook.missing ?? [],
    },
    {
      key: "instagram",
      title: "Instagram Professional",
      desc: "Official Instagram Graph API for Business/Creator images, Reels, and insights.",
      configured: configStatus?.instagram.configured ?? false,
      missing: configStatus?.instagram.missing ?? [],
    },
    {
      key: "youtube",
      title: "YouTube Channels",
      desc: "Official YouTube Data API v3 via Google OAuth 2.0 for video uploads & analytics.",
      configured: configStatus?.youtube.configured ?? false,
      missing: configStatus?.youtube.missing ?? [],
    },
  ];

  return (
    <AppShell
      title="Connected Accounts"
      subtitle="Connect official Facebook Pages, Instagram Professional accounts, and YouTube channels"
    >
      <div className="space-y-6">
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-start gap-2.5">
            <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{error}</span>
          </div>
        )}
        {notice && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-start gap-2.5">
            <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            <span>{notice}</span>
          </div>
        )}

        {/* Platform Integration Cards */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          {platforms.map((p) => (
            <div key={p.key} className="glass-card p-5 flex flex-col justify-between space-y-4">
              <div className="space-y-2.5">
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-lg bg-zinc-900 border border-zinc-800 flex items-center justify-center">
                      <PlatformIcon platform={p.key} className="w-5 h-5" />
                    </div>
                    <h3 className="text-sm font-semibold text-white">
                      {p.title}
                    </h3>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-medium border ${
                      p.configured
                        ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                        : "bg-amber-500/10 text-amber-400 border-amber-500/20"
                    }`}
                  >
                    {p.configured ? "OAuth Ready" : "Setup Needed"}
                  </span>
                </div>
                <p className="text-xs text-zinc-400">{p.desc}</p>
                {!p.configured && p.missing.length > 0 && (
                  <div className="p-2.5 rounded-lg bg-zinc-950 border border-zinc-800 text-[11px] text-zinc-400 space-y-1">
                    <p className="font-medium text-zinc-300 flex items-center gap-1">
                      <Wrench className="w-3 h-3 text-amber-400" /> Missing .env credentials:
                    </p>
                    <p className="font-mono text-amber-300">{p.missing.join(", ")}</p>
                  </div>
                )}
              </div>

              <div className="space-y-2 pt-2 border-t border-zinc-800/80">
                <button
                  onClick={() => startOAuth(p.key)}
                  disabled={!p.configured || connecting === p.key}
                  className="w-full py-2 px-3 rounded-lg bg-violet-600 hover:bg-violet-500 disabled:opacity-40 disabled:cursor-not-allowed text-white text-xs font-medium flex items-center justify-center gap-1.5 transition-colors"
                >
                  {connecting === p.key ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Link2 className="w-3.5 h-3.5" />
                  )}
                  Connect {p.title}
                </button>

                {configStatus?.dev_mock_mode && (
                  <button
                    onClick={() => connectMock(p.key)}
                    disabled={connecting === `mock-${p.key}`}
                    className="w-full py-1.5 px-3 rounded-lg border border-zinc-800 bg-zinc-950 hover:bg-zinc-900 text-zinc-300 text-[11px] font-medium flex items-center justify-center gap-1.5"
                  >
                    <FlaskConical className="w-3.5 h-3.5 text-amber-400" />
                    Add Dev Mock Account
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        {/* Optional Custom Label for Dev Mock Mode */}
        {configStatus?.dev_mock_mode && (
          <div className="glass-card p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-amber-500/20 bg-amber-500/5">
            <div className="text-xs text-amber-200/90">
              <strong className="text-amber-300">Development Mock Mode Active:</strong>{" "}
              Mock accounts are strictly labelled <code className="font-mono">[DEV MOCK]</code> and never represent real social API publishing.
            </div>
            <input
              type="text"
              value={mockName}
              onChange={(e) => setMockName(e.target.value)}
              placeholder="Optional mock profile name..."
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-1.5 text-xs text-white sm:w-64"
            />
          </div>
        )}

        {/* Connected Accounts List */}
        <div className="glass-card p-6 space-y-4">
          <h2 className="text-sm font-semibold text-white">
            Workspace Connected Accounts ({accounts.length})
          </h2>

          {loading ? (
            <div className="py-12 flex items-center justify-center text-zinc-400 gap-2 text-xs">
              <Loader2 className="w-4 h-4 animate-spin text-violet-500" /> Loading accounts...
            </div>
          ) : accounts.length === 0 ? (
            <div className="py-10 text-center text-xs text-zinc-500">
              No social accounts connected yet.
            </div>
          ) : (
            <div className="divide-y divide-zinc-800/80">
              {accounts.map((acc) => (
                <div
                  key={acc.id}
                  className="py-4 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
                >
                  <div className="flex items-center gap-3.5">
                    <div className="w-10 h-10 rounded-xl bg-zinc-900 border border-zinc-800 flex items-center justify-center">
                      <PlatformIcon platform={acc.platform} className="w-5 h-5" />
                    </div>
                    <div>
                      <div className="flex items-center gap-2">
                        <p className="text-sm font-medium text-white">
                          {acc.account_name}
                        </p>
                        {acc.is_mock && (
                          <span className="px-1.5 py-0.5 rounded bg-amber-500/15 text-amber-300 text-[10px] font-mono">
                            DEV MOCK
                          </span>
                        )}
                      </div>
                      <p className="text-xs text-zinc-500">
                        {acc.platform} • ID: {acc.platform_account_id}
                      </p>
                    </div>
                  </div>
                  <div className="flex items-center gap-3">
                    <span
                      className={`px-2.5 py-1 rounded-full text-xs font-medium border ${
                        acc.status === "connected"
                          ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/20"
                          : "bg-rose-500/10 text-rose-400 border-rose-500/20"
                      }`}
                    >
                      {acc.status}
                    </span>
                    <button
                      onClick={() => disconnect(acc.id)}
                      className="p-2 rounded-lg border border-zinc-800 text-zinc-400 hover:text-rose-400 hover:border-rose-500/40 transition-colors"
                      title="Disconnect account"
                    >
                      <Trash2 className="w-4 h-4" />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </AppShell>
  );
}

