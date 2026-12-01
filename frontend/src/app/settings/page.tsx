"use client";

import React, { useState } from "react";
import { CheckCircle2, AlertCircle, Save } from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";

const TIMEZONES = [
  "UTC",
  "America/New_York",
  "America/Chicago",
  "America/Los_Angeles",
  "Europe/London",
  "Europe/Berlin",
  "Asia/Kolkata",
  "Asia/Tokyo",
  "Australia/Sydney",
];

export default function SettingsPage() {
  const { user, refreshAuth } = useAuth();
  const [fullName, setFullName] = useState(user?.full_name || "");
  const [timezone, setTimezone] = useState(user?.timezone || "UTC");
  const [currentPassword, setCurrentPassword] = useState("");
  const [newPassword, setNewPassword] = useState("");
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const saveProfile = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice("");
    setError("");
    try {
      await apiRequest("/api/users/me", {
        method: "PATCH",
        body: JSON.stringify({ full_name: fullName, timezone }),
      });
      setNotice("Profile and timezone preferences saved.");
      await refreshAuth();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to save profile.");
    }
  };

  const changePassword = async (e: React.FormEvent) => {
    e.preventDefault();
    setNotice("");
    setError("");
    try {
      await apiRequest("/api/users/change-password", {
        method: "POST",
        body: JSON.stringify({
          current_password: currentPassword,
          new_password: newPassword,
        }),
      });
      setCurrentPassword("");
      setNewPassword("");
      setNotice("Password updated successfully.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update password.");
    }
  };

  return (
    <AppShell
      title="Settings"
      subtitle="Manage your profile, display timezone, and account security"
    >
      <div className="space-y-6 max-w-2xl">
        {error && (
          <div className="p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 text-xs flex items-center gap-2">
            <AlertCircle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
        {notice && (
          <div className="p-4 rounded-xl bg-emerald-500/10 border border-emerald-500/30 text-emerald-300 text-xs flex items-center gap-2">
            <CheckCircle2 className="w-4 h-4 shrink-0" />
            <span>{notice}</span>
          </div>
        )}

        <form onSubmit={saveProfile} className="glass-card p-6 space-y-4">
          <h2 className="text-sm font-semibold text-white">Profile &amp; Timezone</h2>
          <div className="space-y-1.5">
            <label className="text-xs text-zinc-400 block">Full Name</label>
            <input
              type="text"
              required
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2 text-xs text-white"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs text-zinc-400 block">
              Display Timezone (Scheduling stores UTC internally)
            </label>
            <select
              value={timezone}
              onChange={(e) => setTimezone(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2 text-xs text-white"
            >
              {TIMEZONES.map((tz) => (
                <option key={tz} value={tz}>
                  {tz}
                </option>
              ))}
            </select>
          </div>
          <button
            type="submit"
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs text-white font-medium"
          >
            <Save className="w-3.5 h-3.5" /> Save Changes
          </button>
        </form>

        <form onSubmit={changePassword} className="glass-card p-6 space-y-4">
          <h2 className="text-sm font-semibold text-white">Security &amp; Password</h2>
          <div className="space-y-1.5">
            <label className="text-xs text-zinc-400 block">Current Password</label>
            <input
              type="password"
              required
              value={currentPassword}
              onChange={(e) => setCurrentPassword(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2 text-xs text-white"
            />
          </div>
          <div className="space-y-1.5">
            <label className="text-xs text-zinc-400 block">New Password</label>
            <input
              type="password"
              required
              minLength={8}
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3.5 py-2 text-xs text-white"
            />
          </div>
          <button
            type="submit"
            className="px-4 py-2 rounded-lg border border-zinc-800 bg-zinc-950 hover:bg-zinc-900 text-xs text-white font-medium"
          >
            Update Password
          </button>
        </form>
      </div>
    </AppShell>
  );
}

