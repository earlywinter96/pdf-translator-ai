"use client";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useState } from "react";
import { enterpriseRequest, type Wallet } from "@/lib/enterprise";

type Receipt = { razorpay_order_id: string; razorpay_payment_id: string; razorpay_signature: string };
type Order = { order_id: string; key_id: string; amount: number };

export default function EnterpriseCheckout({ name, amount, wallet }: { name: string; amount: number; wallet: Wallet }) {
  const router = useRouter();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [pending, setPending] = useState<Receipt | null>(null);
  function failed(e: unknown) {
    setBusy(false);
    setError(e instanceof Error ? e.message : "Checkout unavailable");
  }
  async function confirm(receipt: Receipt) {
    setBusy(true);
    setPending(receipt);
    try {
      await enterpriseRequest("verify", receipt);
      router.push("/enterprise/workspace");
    } catch (e) { failed(e); }
  }
  async function buy() {
    setBusy(true);
    setError("");
    try {
      const Razorpay = window.Razorpay;
      if (!Razorpay) throw new Error("Razorpay hasn’t loaded. Please retry.");
      const order = await enterpriseRequest<Order>("order", { plan: name });
      if (order.amount !== amount * 100 || !order.key_id.startsWith("rzp_live_")) {
        throw new Error("Checkout details changed. Refresh before paying.");
      }
      const checkout = new Razorpay({
        key: order.key_id, order_id: order.order_id, amount: order.amount,
        name: "LipiTranslate.in", currency: "INR", description: name + " · Enterprise credits",
        handler: confirm, theme: { color: "#0891b2" },
        modal: { ondismiss: () => setBusy(false) },
      });
      checkout.on("payment.failed", () => setError("Payment failed. No credits added."));
      checkout.open();
    } catch (e) { failed(e); }
  }
  async function recover() {
    setBusy(true);
    setError("");
    try {
      const result = await enterpriseRequest<{ recovered: number }>("recover", {});
      if (result.recovered) router.push("/enterprise/workspace");
      else failed(new Error("No new captured payments found. Check your workspace balance before paying again."));
    } catch (e) { failed(e); }
  }
  const available = wallet.live && wallet.translator;
  return <div className="mt-6">
    <p className="mb-4 text-sm text-gray-300">
      {available ? "Live checkout. A successful payment adds credits to your account. This is a one-time purchase." : "Checkout is temporarily unavailable."}
    </p>
    <div className="flex flex-wrap items-center gap-4">
      <button disabled={busy || (!pending && !available)} onClick={() => pending ? confirm(pending) : buy()}
        className="rounded-xl bg-cyan-400 px-6 py-3 font-semibold text-slate-950 disabled:opacity-50">
        {busy ? "Processing…" : pending ? "Retry verification" : `Pay ₹${amount.toLocaleString("en-IN")} with Razorpay`}
      </button>
      <Link className="text-cyan-300 sm:ml-auto" href="/enterprise/workspace">Workspace · {wallet.balance} credits →</Link>
    </div>
    <button disabled={busy} onClick={recover} className="mt-5 text-sm text-cyan-300 underline">Already paid? Check for missing credits</button>
    {error && <p role="alert" className="mt-3 text-rose-300">{error}</p>}
  </div>;
}
