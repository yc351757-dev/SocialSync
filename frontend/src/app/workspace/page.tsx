"use client";

import React, { useEffect, useState } from "react";
import {
  Briefcase,
  UserPlus,
  Trash2,
  Loader2,
  AlertCircle,
  CheckCircle2,
} from "lucide-react";
import { AppShell } from "@/components/layout/AppShell";
import { useAuth } from "@/context/AuthContext";
import { apiRequest, ApiError } from "@/lib/api";
import { WorkspaceMember, WorkspaceRole } from "@/types";

export default function WorkspacePage() {
  const { currentWorkspace, refreshAuth } = useAuth();
  const [members, setMembers] = useState<WorkspaceMember[]>([]);
  const [newWsName, setNewWsName] = useState("");
  const [renameWs, setRenameWs] = useState("");
  const [inviteEmail, setInviteEmail] = useState("");
  const [inviteRole, setInviteRole] = useState<WorkspaceRole>("editor");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadMembers = async () => {
    if (!currentWorkspace) return;
    setRenameWs(currentWorkspace.name);
    setLoading(true);
    try {
      const list = await apiRequest<WorkspaceMember[]>("/api/workspaces/members");
      setMembers(list);
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to load members.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadMembers();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [currentWorkspace?.id]);

  const createWorkspace = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newWsName.trim()) return;
    setError("");
    setNotice("");
    try {
      await apiRequest("/api/workspaces", {
        method: "POST",
        body: JSON.stringify({ name: newWsName }),
      });
      setNewWsName("");
      setNotice("Workspace created.");
      await refreshAuth();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to create workspace.");
    }
  };

  const updateWorkspaceName = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      await apiRequest("/api/workspaces/current", {
        method: "PATCH",
        body: JSON.stringify({ name: renameWs }),
      });
      setNotice("Workspace updated.");
      await refreshAuth();
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update workspace.");
    }
  };

  const inviteMember = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setNotice("");
    try {
      const m = await apiRequest<WorkspaceMember>("/api/workspaces/members", {
        method: "POST",
        body: JSON.stringify({ email: inviteEmail, role: inviteRole }),
      });
      setMembers((prev) => [...prev, m]);
      setInviteEmail("");
      setNotice("Member added to workspace.");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to add member.");
    }
  };

  const changeRole = async (memberId: string, role: WorkspaceRole) => {
    try {
      const updated = await apiRequest<WorkspaceMember>(
        `/api/workspaces/members/${memberId}`,
        { method: "PATCH", body: JSON.stringify({ role }) }
      );
      setMembers((prev) =>
        prev.map((m) => (m.id === memberId ? updated : m))
      );
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to update role.");
    }
  };

  const removeMember = async (memberId: string) => {
    try {
      await apiRequest(`/api/workspaces/members/${memberId}`, {
        method: "DELETE",
      });
      setMembers((prev) => prev.filter((m) => m.id !== memberId));
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Failed to remove member.");
    }
  };

  return (
    <AppShell
      title="Workspace"
      subtitle="Manage multi-client workspaces, team members, and role-based permissions"
    >
      <div className="space-y-6 max-w-4xl">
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

        <div className="grid grid-cols-1 md:grid-cols-2 gap-6">
          <form onSubmit={updateWorkspaceName} className="glass-card p-5 space-y-3">
            <h2 className="text-sm font-semibold text-white flex items-center gap-2">
              <Briefcase className="w-4 h-4 text-violet-400" /> Current Workspace
            </h2>
            <input
              type="text"
              value={renameWs}
              onChange={(e) => setRenameWs(e.target.value)}
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="px-3.5 py-2 rounded-lg bg-zinc-900 border border-zinc-800 hover:border-zinc-700 text-xs text-white"
            >
              Rename Workspace
            </button>
          </form>

          <form onSubmit={createWorkspace} className="glass-card p-5 space-y-3">
            <h2 className="text-sm font-semibold text-white">
              Create New Workspace
            </h2>
            <input
              type="text"
              value={newWsName}
              onChange={(e) => setNewWsName(e.target.value)}
              placeholder="e.g. Client Brand Studio"
              className="w-full bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
            />
            <button
              type="submit"
              className="px-3.5 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs text-white font-medium"
            >
              Create Workspace
            </button>
          </form>
        </div>

        {/* Invite Member */}
        <form onSubmit={inviteMember} className="glass-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white flex items-center gap-2">
            <UserPlus className="w-4 h-4 text-violet-400" /> Add Team Member
          </h2>
          <div className="flex flex-col sm:flex-row gap-2.5">
            <input
              type="email"
              required
              value={inviteEmail}
              onChange={(e) => setInviteEmail(e.target.value)}
              placeholder="teammate@agency.com"
              className="flex-1 bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value as WorkspaceRole)}
              className="bg-zinc-950 border border-zinc-800 rounded-lg px-3 py-2 text-xs text-white"
            >
              <option value="admin">Admin</option>
              <option value="editor">Editor</option>
              <option value="viewer">Viewer</option>
            </select>
            <button
              type="submit"
              className="px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-xs text-white font-medium"
            >
              Add Member
            </button>
          </div>
        </form>

        {/* Members List */}
        <div className="glass-card p-5 space-y-3">
          <h2 className="text-sm font-semibold text-white">
            Workspace Members ({members.length})
          </h2>
          {loading ? (
            <div className="py-8 flex justify-center">
              <Loader2 className="w-5 h-5 animate-spin text-violet-500" />
            </div>
          ) : (
            <div className="divide-y divide-zinc-800/80">
              {members.map((m) => (
                <div
                  key={m.id}
                  className="py-3 flex items-center justify-between gap-3 text-xs"
                >
                  <div>
                    <p className="font-medium text-white">{m.full_name}</p>
                    <p className="text-zinc-500">{m.email}</p>
                  </div>
                  <div className="flex items-center gap-2">
                    {m.role === "owner" ? (
                      <span className="px-2.5 py-1 rounded-full bg-violet-500/15 text-violet-300 border border-violet-500/30">
                        owner
                      </span>
                    ) : (
                      <>
                        <select
                          value={m.role}
                          onChange={(e) =>
                            changeRole(m.id, e.target.value as WorkspaceRole)
                          }
                          className="bg-zinc-950 border border-zinc-800 rounded-lg px-2.5 py-1 text-xs text-zinc-200"
                        >
                          <option value="admin">admin</option>
                          <option value="editor">editor</option>
                          <option value="viewer">viewer</option>
                        </select>
                        <button
                          onClick={() => removeMember(m.id)}
                          className="p-1.5 rounded-lg text-zinc-400 hover:text-rose-400"
                        >
                          <Trash2 className="w-4 h-4" />
                        </button>
                      </>
                    )}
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

