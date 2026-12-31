"use client";

import { SALES_EMAIL } from "@/lib/contact";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { GoogleAuthProvider, onAuthStateChanged, signInWithPopup, signOut, type User } from "firebase/auth";
import { firebaseAuth, firebaseConfigError } from "@/lib/firebase";

import EnterpriseEmail from "./EnterpriseEmail";

const API_BASE = process.env.NEXT_PUBLIC_API_BASE || "https://lipitranslate-api-500686400179.us-central1.run.app";

function EnterpriseContact() {
  return (
    <p className="mt-5 text-center text-sm text-gray-300">
      Questions about Enterprise access?{" "}
      <a className="break-all text-cyan-300 hover:underline" href={`mailto:${SALES_EMAIL}`}>{SALES_EMAIL}</a>
    </p>
  );
}

export default function EnterpriseAccess() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [registered, setRegistered] = useState(false);
  const [registeredEmail, setRegisteredEmail] = useState("");

  useEffect(() => {
    if (firebaseConfigError) {
      setError(firebaseConfigError);
      setLoading(false);
      return;
    }
    return onAuthStateChanged(firebaseAuth, async (nextUser) => {
      setUser(nextUser);
      setRegistered(false);
      setRegisteredEmail("");
      setError("");
      setLoading(false);
      if (!nextUser) return;
      try {
        const token = await nextUser.getIdToken();
        const response = await fetch(`${API_BASE}/api/enterprise/waitlist`, {
          method: "POST",
          headers: { Authorization: `Bearer ${token}`, "Content-Type": "application/json" },
          body: JSON.stringify({ source: "enterprise_page" }),
        });
        if (!response.ok) {
          let detail = "Enterprise registration is temporarily unavailable.";
          try {
            const failure = await response.json() as { detail?: string };
            if (failure.detail) detail = failure.detail;
          } catch {
            // Keep the friendly fallback when the API does not return JSON.
          }
          throw new Error(detail);
        }
        const registration = await response.json() as { owner_preview?: boolean; preview_available?: boolean; email?: string };
        if (firebaseAuth.currentUser !== nextUser) return;
        setRegisteredEmail(registration.email?.trim() || nextUser.email?.trim() || "");
        setRegistered(true);
        setError("");
        if (registration.owner_preview === true && registration.preview_available === true) {
          router.replace("/enterprise/plans");
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Enterprise registration is temporarily unavailable.");
      }
    });
  }, [router]);

  const signIn = async () => {
    setError("");
    if (firebaseConfigError) {
      setError(firebaseConfigError);
      return;
    }
    setLoading(true);
    try {
      const provider = new GoogleAuthProvider();
      // Always show Google's account chooser so users are not silently tied
      // to whichever account happens to be active in the browser.
      provider.setCustomParameters({ prompt: "select_account" });
      await signInWithPopup(firebaseAuth, provider);
    } catch (err) {
      if (!(err instanceof Error && /popup-closed-by-user|user-cancelled/.test(err.message))) setError("Google sign-in could not be completed. Please try again.");
      setLoading(false);
    }
  };

  if (loading) return <div className="rounded-2xl border border-cyan-400/20 bg-slate-900/70 p-8 text-center text-gray-400">Checking enterprise access…</div>;

  if (!user) {
    return <div className="rounded-2xl border border-cyan-400/20 bg-slate-900/70 p-8 text-center shadow-2xl shadow-cyan-950/20">
      <div className="mb-3 text-xs font-semibold tracking-[0.2em] text-cyan-300">ENTERPRISE ACCESS</div>
      <h1 className="text-3xl font-semibold text-white">Sign in or create an account</h1>
      <p className="mx-auto mt-3 max-w-lg text-gray-400">Sign in to register your interest in LipiTranslate.in Enterprise. Plans are coming soon.</p>
      <button type="button" onClick={signIn} className="mt-7 inline-flex w-full max-w-sm items-center justify-center gap-3 rounded-xl bg-white px-3 py-3 font-semibold text-slate-900 transition hover:bg-cyan-50">
        <svg aria-hidden="true" viewBox="0 0 24 24" className="h-5 w-5 shrink-0">
          <path fill="#4285F4" d="M22.6 12.2c0-.8-.1-1.5-.2-2.2H12v4.3h6a5.1 5.1 0 0 1-2.2 3.3v2.8h3.6c2.1-1.9 3.2-4.8 3.2-8.2Z"/>
          <path fill="#34A853" d="M12 23c3 0 5.5-1 7.4-2.6l-3.6-2.8a6.7 6.7 0 0 1-10-3.5H2.1V17A11 11 0 0 0 12 23Z"/>
          <path fill="#FBBC05" d="M5.8 14.1a7 7 0 0 1 0-4.2V7H2.1a11 11 0 0 0 0 10Z"/>
          <path fill="#EA4335" d="M12 5.4c1.7 0 3.2.6 4.3 1.7l3.2-3.2A11 11 0 0 0 2.1 7l3.7 2.9A6.6 6.6 0 0 1 12 5.4Z"/>
        </svg>
        Continue with Google
      </button>
      {!firebaseConfigError && <EnterpriseEmail api={API_BASE} />}
      <EnterpriseContact />
      {error && <p className="mt-4 text-sm text-rose-300" role="alert">{error}</p>}
    </div>;
  }

  return <div className="rounded-2xl border border-cyan-400/20 bg-slate-900/70 p-8 shadow-2xl shadow-cyan-950/20">
    <div className="flex flex-wrap items-start justify-between gap-4">
      <div><div className="text-xs font-semibold tracking-[0.2em] text-cyan-300">SIGNED IN</div><h1 className="mt-2 text-3xl font-semibold text-white">Welcome to Enterprise access.</h1><p className="mt-2 text-gray-400">{user.email}</p></div>
      <button onClick={() => signOut(firebaseAuth)} className="rounded-lg border border-gray-700 px-4 py-2 text-sm text-gray-300 hover:border-cyan-400/50">Sign out</button>
    </div>
    <div className="mt-8 rounded-xl border border-amber-300/20 bg-amber-300/5 p-5">
      <h2 className="font-semibold text-amber-100">{registered ? "Thanks for signing up!" : "Saving your Enterprise interest…"}</h2>
      <p className="mt-2 text-sm text-gray-400">{registered ? "Your email has been stored. We’ll notify you when Enterprise plans are live." : "Registering your email for the launch invitation…"}</p>
      <label className="mt-5 block text-left text-xs font-semibold uppercase tracking-[0.16em] text-cyan-200" htmlFor="enterprise-email">Launch email</label>
      <input id="enterprise-email" className="mt-2 w-full rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-gray-200" value={registeredEmail || user.email || "Email unavailable"} readOnly aria-describedby="enterprise-email-help" />
      <p id="enterprise-email-help" className="mt-2 text-xs text-gray-500">This is the email address we’ll use for the Enterprise launch invitation.</p>
      <EnterpriseContact />
      {error && <p className="mt-3 text-sm text-rose-300" role="alert">{error}</p>}
    </div>
  </div>;
}

