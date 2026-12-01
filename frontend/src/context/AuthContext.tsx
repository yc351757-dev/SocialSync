"use client";

import React, {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useState,
} from "react";
import {
  apiRequest,
  getStoredToken,
  getStoredWorkspaceId,
  setStoredToken,
  setStoredWorkspaceId,
} from "@/lib/api";
import { User, Workspace } from "@/types";

interface AuthContextValue {
  user: User | null;
  workspaces: Workspace[];
  currentWorkspace: Workspace | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (
    fullName: string,
    email: string,
    password: string,
    workspaceName?: string
  ) => Promise<void>;
  logout: () => Promise<void>;
  refreshAuth: () => Promise<void>;
  switchWorkspace: (workspaceId: string) => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [workspaces, setWorkspaces] = useState<Workspace[]>([]);
  const [currentWorkspace, setCurrentWorkspace] = useState<Workspace | null>(null);
  const [loading, setLoading] = useState(true);

  const syncWorkspaceSelection = useCallback((wsList: Workspace[]) => {
    setWorkspaces(wsList);
    if (wsList.length === 0) {
      setCurrentWorkspace(null);
      setStoredWorkspaceId(null);
      return;
    }
    const storedId = getStoredWorkspaceId();
    const match = wsList.find((w) => w.id === storedId) || wsList[0];
    setCurrentWorkspace(match);
    setStoredWorkspaceId(match.id);
  }, []);

  const refreshAuth = useCallback(async () => {
    const token = getStoredToken();
    if (!token) {
      try {
        // Also attempt cookie-based session check
        const me = await apiRequest<{ user: User; workspaces: Workspace[] }>(
          "/api/auth/me"
        );
        setUser(me.user);
        syncWorkspaceSelection(me.workspaces);
      } catch {
        setUser(null);
        setWorkspaces([]);
        setCurrentWorkspace(null);
      } finally {
        setLoading(false);
      }
      return;
    }

    try {
      const me = await apiRequest<{ user: User; workspaces: Workspace[] }>(
        "/api/auth/me"
      );
      setUser(me.user);
      syncWorkspaceSelection(me.workspaces);
    } catch {
      setStoredToken(null);
      setUser(null);
      setWorkspaces([]);
      setCurrentWorkspace(null);
    } finally {
      setLoading(false);
    }
  }, [syncWorkspaceSelection]);

  useEffect(() => {
    refreshAuth();
  }, [refreshAuth]);

  const login = async (email: string, password: string) => {
    const data = await apiRequest<{
      access_token: string;
      user: User;
      workspaces: Workspace[];
    }>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify({ email, password }),
    });
    setStoredToken(data.access_token);
    setUser(data.user);
    syncWorkspaceSelection(data.workspaces);
  };

  const register = async (
    fullName: string,
    email: string,
    password: string,
    workspaceName?: string
  ) => {
    const data = await apiRequest<{
      access_token: string;
      user: User;
      workspaces: Workspace[];
    }>("/api/auth/register", {
      method: "POST",
      body: JSON.stringify({
        full_name: fullName,
        email,
        password,
        workspace_name: workspaceName || undefined,
      }),
    });
    setStoredToken(data.access_token);
    setUser(data.user);
    syncWorkspaceSelection(data.workspaces);
  };

  const logout = async () => {
    try {
      await apiRequest("/api/auth/logout", { method: "POST" });
    } catch {
      // ignore
    }
    setStoredToken(null);
    setStoredWorkspaceId(null);
    setUser(null);
    setWorkspaces([]);
    setCurrentWorkspace(null);
  };

  const switchWorkspace = (workspaceId: string) => {
    const match = workspaces.find((w) => w.id === workspaceId);
    if (match) {
      setCurrentWorkspace(match);
      setStoredWorkspaceId(match.id);
    }
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        workspaces,
        currentWorkspace,
        loading,
        login,
        register,
        logout,
        refreshAuth,
        switchWorkspace,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return ctx;
}

