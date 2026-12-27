"use client";

import { useEffect, useState } from "react";
import { signInWithCustomToken } from "firebase/auth";
import { firebaseAuth } from "@/lib/firebase";

export default function EnterpriseEmail({ api }: { api: string }) {
  const [enabled, setEnabled] = useState(false);
  const [email, setEmail] = useState("");
  const [code, setCode] = useState("");
  const [sent, setSent] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [seconds, setSeconds] = useState(0);

  useEffect(() => {
    const controller = new AbortController();
    fetch(api + "/api/enterprise/auth/options", { signal: controller.signal, cache: "no-store" })
      .then(r => r.ok ? r.json() : null).then(data => setEnabled(data?.email_otp === true))
      .catch(() => {});
    return () => controller.abort();
  }, [api]);

  useEffect(() => {
    if (!seconds) return;
    const timer = setTimeout(() => setSeconds(seconds - 1), 1000);
    return () => clearTimeout(timer);
  }, [seconds]);

  async function submit(verify: boolean) {
    setBusy(true);
    setError("");
    try {
      const response = await fetch(api + "/api/enterprise/auth/" + (verify ? "verify" : "code"), {
        method: "POST", headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email: email.trim(), ...(verify ? {code} : {}) }),
      });
      const data = await response.json();
      if (!response.ok) {
        setError(typeof data.detail === "string" ? data.detail : "Check your details and try again.");
        return;
      }
      if (verify) await signInWithCustomToken(firebaseAuth, data.token);
      else { setSent(true); setCode(""); setSeconds(60); }
    } catch {
      setError("Email sign-in is unavailable. Please try Google sign-in.");
    } finally { setBusy(false); }
  }

  if (!enabled) return null;
  const input = "mt-2 w-full rounded-xl border border-white/20 bg-black/30 px-4 py-3 text-white focus:border-cyan-400";
  return <form className="mx-auto mt-6 max-w-sm text-left" onSubmit={e => {e.preventDefault(); void submit(sent);}}>
    <div className="mb-4 flex items-center gap-3 text-sm text-gray-400"><hr className="flex-1 border-white/15"/>or<hr className="flex-1 border-white/15"/></div>
    {sent ? <>
      <p role="status" className="mb-4 break-words text-sm text-gray-300">Check {email} for your code. It expires in 5 minutes.</p>
      <label>Verification code<input className={input} required inputMode="numeric" autoComplete="one-time-code" maxLength={6} pattern="[0-9]{6}" value={code} onChange={e=>setCode(e.target.value.replace(/\D/g,""))}/></label>
    </> : <label>Work email<input className={input} type="email" required maxLength={254} autoComplete="email" placeholder="you@company.com" value={email} onChange={e=>setEmail(e.target.value)} disabled={busy}/></label>}
    {error && <p className="mt-3 text-sm text-rose-300" role="alert">{error}</p>}
    <button disabled={busy} className="mt-5 w-full rounded-xl bg-gradient-to-r from-indigo-600 to-cyan-600 py-3 font-semibold text-white disabled:opacity-60">
      {busy ? "Please wait…" : sent ? "Verify and continue" : "Send verification code"}
    </button>
    {sent && <div className="mt-4 flex justify-between text-sm text-cyan-300">
      <button type="button" disabled={busy} onClick={()=>{setSent(false);setCode("");setError("");}}>Change email</button>
      <button type="button" disabled={busy||seconds>0} onClick={()=>submit(false)} className="disabled:text-gray-400">{seconds ? `Resend in ${seconds}s` : "Resend code"}</button>
    </div>}
  </form>;
}
