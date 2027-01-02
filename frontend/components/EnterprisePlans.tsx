"use client";

import Link from "next/link";

import { useEffect, useState } from "react";
import { onAuthStateChanged, signOut } from "firebase/auth";
import { useRouter } from "next/navigation";
import { firebaseAuth, firebaseConfigError } from "@/lib/firebase";

import EnterpriseCheckout from "./EnterpriseCheckout";
import { type Wallet } from "@/lib/enterprise";

const api = process.env.NEXT_PUBLIC_API_BASE || "https://lipitranslate-api-500686400179.us-central1.run.app";
type Plan = { name: string; amount_paise: number; credits: number; base: number; bonus: number };
type Catalog = Wallet & { plans: Plan[]; characters_per_credit: number };

export default function EnterprisePlans() {
  const router = useRouter();
  const [catalog, setCatalog] = useState<Catalog | null>(null);
  const [selected, setSelected] = useState(0);
  const [error, setError] = useState(firebaseConfigError);
  const [attempt, setAttempt] = useState(0);

  useEffect(() => {
    if (firebaseConfigError) return;
    let active: AbortController | undefined;
    const unsubscribe = onAuthStateChanged(firebaseAuth, async (user) => {
      active?.abort();
      setCatalog(null);
      setError("");
      if (!user) return router.replace("/enterprise");
      active = new AbortController();
      const { signal } = active;
      try {
        const token = await user.getIdToken();
        const response = await fetch(`${api}/api/enterprise/account`, {
          headers: { Authorization: `Bearer ${token}` }, cache: "no-store", signal,
        });
        if (signal.aborted) return;
        if (response.status === 403 || response.status === 404) return router.replace("/enterprise");
        if (!response.ok) throw new Error();
        const data: Catalog = await response.json();
        if (!data.plans?.length) throw new Error();
        if (!signal.aborted) {
          setSelected(0);
          setCatalog(data);
        }
      } catch {
        if (!signal.aborted) setError("We couldn’t load the plans. Please try again.");
      }
    });
    return () => { active?.abort(); unsubscribe(); };
  }, [router, attempt]);

  if (error) return <div className="mt-10" role="alert">{error} <button className="text-cyan-300" onClick={() => setAttempt(attempt + 1)}>Retry</button></div>;
  if (!catalog) return <p role="status" className="mt-10 text-gray-300">Checking Enterprise access…</p>;
  const plan = catalog.plans[selected];
  const limit = catalog.characters_per_credit.toLocaleString("en-IN");
  return (
    <>

      <header className="my-10 text-center">
        <p className="text-xs font-semibold tracking-widest text-cyan-300">OWNER PREVIEW · NEW YEAR OFFER</p>
        <h1 className="mt-3 text-3xl font-bold text-white sm:text-4xl">Enterprise translation packs</h1>
        <p className="mt-4 text-gray-300">Packs include bonus credits and are valid for 12 months. Free signup credits are valid for 30 days.</p>
        {catalog.balance > 0 && <Link className="mt-4 inline-block font-semibold text-cyan-300 underline" href="/enterprise/workspace">
          Open workspace · {catalog.balance} credits available →
        </Link>}
      </header>
      <section aria-label="Translation packs" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {catalog.plans.map((item, index) => (
          <button key={item.name} type="button" aria-pressed={selected === index} onClick={() => setSelected(index)}
            className={`rounded-2xl border p-6 text-left transition focus-visible:outline-2 focus-visible:outline-cyan-300 ${selected === index ? "border-cyan-400 bg-cyan-400/10" : "border-white/15 bg-white/5 hover:border-cyan-300/70"}`}>
            <span className="text-lg font-semibold text-white">{item.name}</span>
            <span className="my-4 block text-3xl font-bold text-white">₹{(item.amount_paise / 100).toLocaleString("en-IN")}</span>
            <span className="block font-semibold text-cyan-200">{item.credits} page credits</span>
            <span className="mt-1 block text-sm text-gray-300">{item.base} included + {item.bonus} free</span>
          </button>
        ))}
      </section>
      <section className="mt-6 rounded-2xl border border-white/10 bg-slate-900/60 p-6 text-gray-300">
        <h2 aria-live="polite" className="font-semibold text-white">{plan.name} · ₹{(plan.amount_paise / 100 / plan.credits).toFixed(2)} per credit · Up to {plan.credits} pages</h2>
        <p className="mt-2 text-sm leading-6">Each page uses one credit per {limit} characters, rounded up. For example, a page with 2,000 characters uses two credits.</p>
      </section>
      <EnterpriseCheckout name={plan.name} amount={plan.amount_paise / 100} wallet={catalog} />
      <button className="mt-6 text-sm text-cyan-300" onClick={() => signOut(firebaseAuth)}>Sign out</button>
    </>
  );
}
