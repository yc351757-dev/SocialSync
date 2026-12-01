"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { CheckCircle2, AlertCircle, Loader2 } from "lucide-react";
import { apiRequest, ApiError } from "@/lib/api";

export default function VerifyEmailPage() {
  const [status, setStatus] = useState<"loading" | "success" | "error">("loading");
  const [message, setMessage] = useState("Verifying your email address...");

  useEffect(() => {
    const params = new URLSearchParams(window.location.search);
    const token = params.get("token");
    if (!token) {
      setStatus("error");
      setMessage("Missing verification token.");
      return;
    }

    apiRequest<{ message: string }>("/api/auth/verify-email", {
      method: "POST",
      body: JSON.stringify({ token }),
    })
      .then((res) => {
        setStatus("success");
        setMessage(res.message);
      })
      .catch((err) => {
        setStatus("error");
        setMessage(err instanceof ApiError ? err.message : "Verification failed.");
      });
  }, []);

  return (
    <div className="min-h-screen bg-[#09090b] flex items-center justify-center px-4">
      <div className="glass-card p-8 max-w-md w-full text-center space-y-4">
        {status === "loading" && <Loader2 className="w-8 h-8 animate-spin text-violet-500 mx-auto" />}
        {status === "success" && <CheckCircle2 className="w-8 h-8 text-emerald-400 mx-auto" />}
        {status === "error" && <AlertCircle className="w-8 h-8 text-rose-400 mx-auto" />}
        <h1 className="text-lg font-semibold text-white">Email Verification</h1>
        <p className="text-sm text-zinc-400">{message}</p>
        <Link
          href="/"
          className="inline-block px-4 py-2 rounded-lg bg-violet-600 hover:bg-violet-500 text-white text-sm font-medium"
        >
          Go to Dashboard
        </Link>
      </div>
    </div>
  );
}

