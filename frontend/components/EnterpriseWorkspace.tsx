"use client";

import { onAuthStateChanged, signOut } from "firebase/auth";
import { firebaseAuth } from "@/lib/firebase";
import Link from "next/link";
import { useCallback, useEffect, useState } from "react";
import ConvertClient from "./ConvertClient";
import { enterpriseRequest, type Wallet } from "@/lib/enterprise";

export default function EnterpriseWorkspace() {
  const [wallet, setWallet] = useState<Wallet | null>(null);
  const [error, setError] = useState(false);
  const refresh = useCallback(() => {
    enterpriseRequest<Wallet>("account").then(data => { setWallet(data); setError(false); }).catch(() => setError(true));
  }, []);
  useEffect(() => {
    const unsubscribe = onAuthStateChanged(firebaseAuth, user => {
      setWallet(null);
      if (user) refresh();
      else location.replace("/enterprise");
    });
    window.addEventListener("focus", refresh);
    return () => { unsubscribe(); window.removeEventListener("focus", refresh); };
  }, [refresh]);
  return <div className="enterprise-workspace">
    <section className="mx-auto max-w-4xl px-6 pt-9 lg:px-0">
      {wallet && <button className="mb-3 text-sm text-cyan-300" onClick={() => signOut(firebaseAuth)}>Sign out</button>}
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-cyan-400/25 bg-cyan-950/30 p-5">
        <div><p className="text-xs font-semibold uppercase tracking-widest text-cyan-300">Enterprise workspace</p>
          <p aria-live="polite" className="mt-1 text-xl font-semibold text-white">{wallet ? `${wallet.balance} credits available` : "Checking balance…"}</p>
        </div>
        <Link href="/enterprise/plans" className="rounded-lg border border-cyan-400/40 px-4 py-2 text-cyan-200 hover:bg-cyan-400/10">Add credits</Link>
      </div>
      {wallet?.grants?.map((grant, index) => (
        <p key={index} className="mt-2 text-sm text-gray-300">
          {grant.label} · {grant.remaining} remaining{grant.valid_until && ` · Valid through ${grant.valid_until} IST`}
        </p>
      ))}
      {error && <button className="mt-2 text-rose-200" onClick={refresh}>Couldn’t load balance. Retry</button>}
      {wallet && <details className="mt-3 text-sm text-gray-300"><summary className="cursor-pointer text-cyan-200">Credit history</summary>
        {!wallet.history.length && <p className="mt-2">No activity yet.</p>}
        {wallet.history.map((row, i) => <div key={i} className="flex justify-between gap-4 border-b border-white/10 py-3">
          <span>{row.label} <span className="block text-xs text-gray-400">{new Date(row.created).toLocaleString()}</span></span>
          <strong className={row.delta > 0 ? "text-emerald-300" : "text-white"}>{row.delta > 0 && "+"}{row.delta}</strong>
        </div>)}</details>}
    </section>
    {wallet && <ConvertClient enterprise={{balance: wallet.balance, translator: wallet.translator, refresh}} />}
  </div>;
}
