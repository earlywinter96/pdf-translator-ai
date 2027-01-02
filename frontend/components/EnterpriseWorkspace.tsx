"use client";

import { onAuthStateChanged, signOut } from "firebase/auth";
import { firebaseAuth } from "@/lib/firebase";
import { ArrowDownLeft, ArrowUpRight, History, LogOut, Plus, WalletCards } from "lucide-react";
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
  return <WorkspaceView wallet={wallet} error={error} refresh={refresh} onExit={() => signOut(firebaseAuth)} />;
}

type Props = { wallet: Wallet | null; error: boolean; refresh: () => void; onExit: () => void };

function credits(n: number) {
  return n === 1 ? "1 credit" : `${n} credits`;
}

export function WorkspaceView({ wallet, error, refresh, onExit }: Props) {
  return <div className="enterprise-workspace">
    <div className="mx-auto max-w-7xl px-4 pb-16 pt-6 sm:px-6 lg:px-8 lg:pt-9">
      <header className="mb-6 flex items-center justify-between gap-3 border-b border-white/10 pb-5">
        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-widest text-cyan-300">Enterprise workspace</p>
          <h1 className="text-2xl font-semibold tracking-tight text-white sm:text-3xl">Translate a PDF</h1>
          {wallet && <a className="mt-2 inline-block text-sm text-cyan-300 lg:hidden" href="#credit-panel">{credits(wallet.balance)} available · View history ↓</a>}
        </div>
        {wallet && <button className="flex items-center gap-2 whitespace-nowrap rounded-lg px-3 py-2 text-sm text-slate-300 hover:bg-white/5" onClick={onExit}>
          <LogOut size={16} /> Sign out
        </button>}
      </header>
      <div className="grid items-start gap-6 lg:grid-cols-[minmax(0,1fr)_21rem] xl:gap-8">
        <aside id="credit-panel" className="order-last scroll-mt-20 min-w-0 rounded-2xl border border-white/10 bg-white/[0.04] lg:order-none lg:col-start-2 lg:row-start-1" aria-label="Enterprise credits">
          <div className="p-4 sm:p-5">
            <div className="flex items-center justify-between gap-2">
              <div>
                <h2 className="flex items-center gap-2 text-sm text-slate-300"><WalletCards size={17} className="text-cyan-300"/> Available balance</h2>
                <p aria-live="polite" className="mt-2 text-2xl font-semibold tracking-tight text-white">{wallet ? credits(wallet.balance) : "Checking…"}</p>
              </div>
              <Link href="/enterprise/plans" className="flex items-center gap-1 rounded-lg border border-cyan-400/40 px-2.5 py-2 text-sm font-medium text-cyan-300 hover:bg-cyan-400/10"><Plus size={15}/>Add credits</Link>
            </div>
            {wallet?.grants?.map((grant, index) => (
              <div key={index} className="mt-4 border-t border-white/10 pt-3 text-sm text-slate-300">
                <div className="flex justify-between gap-2"><span>{grant.label}</span><span>{grant.remaining} left</span></div>
                {grant.valid_until && <p className="mt-1 text-xs text-slate-400">Valid through {grant.valid_until} IST</p>}
              </div>
            ))}
            {error && <button className="mt-2 text-rose-200" onClick={refresh}>Couldn’t load balance. Retry</button>}
          </div>
          {wallet && <details className="group border-t border-white/10 text-sm">
            <summary className="flex cursor-pointer list-none items-center gap-2 px-5 py-4 font-medium text-white hover:bg-white/5">
              <History size={17} className="text-cyan-300"/>Credit history
              <span aria-hidden className="ml-auto text-lg text-slate-400 group-open:hidden">+</span>
              <span aria-hidden className="ml-auto hidden text-lg text-slate-400 group-open:block">−</span>
            </summary>
            <ul className="max-h-80 overflow-y-auto px-5 pb-2">
              {!wallet.history.length && <li className="pb-3 text-slate-400">No activity yet.</li>}
              {wallet.history.map((row, i) => {
                const gain = row.delta > 0;
                const Icon = gain ? ArrowDownLeft : ArrowUpRight;
                return <li key={i} className="flex items-start gap-2 border-t border-white/10 py-3">
                  <Icon size={16} className={gain ? "mt-0.5 text-emerald-300" : "mt-0.5 text-slate-400"}/>
                  <div className="text-slate-300">{row.label.replace(/(\d+) page\(s\)/, (_, value) => value === "1" ? "1 page" : value + " pages")}
                    <time className="mt-1 block text-xs text-slate-400" dateTime={row.created}>{new Date(row.created).toLocaleString("en-IN", { day:"numeric", month:"short", year:"numeric", hour:"numeric", minute:"2-digit", timeZone:"Asia/Kolkata" })} IST</time>
                  </div>
                  <strong className={`ml-auto tabular-nums ${gain ? "text-emerald-300" : "text-white"}`}>{gain && "+"}{row.delta}</strong>
                </li>;
              })}
            </ul>
          </details>}
        </aside>
        <div className="min-w-0 lg:col-start-1 lg:row-start-1">
          {wallet && <ConvertClient enterprise={{balance: wallet.balance, translator: wallet.translator, refresh}} />}
        </div>
      </div>
    </div>
  </div>;
}
