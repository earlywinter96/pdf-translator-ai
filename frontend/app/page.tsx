import Link from "next/link";
import {
  ArrowRight, Check, FileCheck2, FileUp, Languages, PanelsTopLeft,
  ScanEye, ShieldCheck, Sparkles,
} from "lucide-react";

const steps = [
  {
    icon: FileUp,
    title: "Upload your PDF",
    detail: "Choose your languages and upload a digital or scanned PDF. OCR reads text from scanned pages.",
  },
  {
    icon: ScanEye,
    title: "Check the free preview",
    detail: "Compare the first translated page with the original. Check the wording and layout before you pay.",
  },
  {
    icon: FileCheck2,
    title: "Download your translation",
    detail: "Review the price for your document, pay securely through Razorpay and download your translated PDF.",
  },
];

export default function HomePage() {
  return (
    <div className="-mt-4 bg-[#020617]" style={{ fontFamily: "var(--font-inter), sans-serif" }}>
      <section className="relative isolate overflow-hidden px-5 py-14 text-center sm:py-20 lg:py-24">
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10"
          style={{
            background: "var(--hero-glow)",
          }}
        />
        <div
          aria-hidden="true"
          className="absolute inset-0 -z-10 opacity-40"
          style={{
            backgroundImage: "linear-gradient(var(--grid-line) 1px, transparent 1px), linear-gradient(90deg,var(--grid-line) 1px, transparent 1px)",
            backgroundSize: "56px 56px",
            maskImage: "radial-gradient(ellipse at 50% 15%, black, transparent 77%)",
          }}
        />
        <span className="inline-flex items-center gap-2 rounded-full border border-cyan-300/20 bg-cyan-400/5 px-3.5 py-1.5 text-xs font-medium text-cyan-200">
          <Sparkles size={14} aria-hidden="true" /> Powered by Sarvam AI
        </span>
        <h1 className="mt-6 text-balance text-[clamp(2.25rem,5.5vw,4.75rem)] font-bold leading-[1.1] tracking-[-0.05em] text-white">
          Translate PDFs.{" "}
          <span className="block bg-gradient-to-r from-cyan-200 via-cyan-400 to-sky-400 bg-clip-text text-transparent">
            Preserve the original layout.
          </span>
        </h1>
        <p className="mx-auto mt-6 max-w-2xl text-balance text-base leading-relaxed text-slate-300 sm:text-xl sm:leading-relaxed">
          Translate between Gujarati, Hindi, Marathi and English. AI-powered OCR reads scanned PDFs, too.
        </p>
        <div className="mx-auto mt-8 flex max-w-xs flex-col justify-center gap-3 sm:max-w-none sm:flex-row">
          <Link href="/convert" className="group flex items-center justify-center gap-3 rounded-xl bg-cyan-400 px-7 py-4 font-semibold text-slate-950 shadow-lg shadow-cyan-400/10 transition hover:bg-cyan-300">
            <Languages size={21} aria-hidden="true" /> Translate PDF
            <ArrowRight size={19} aria-hidden="true" className="motion-safe:transition-transform group-hover:translate-x-1" />
          </Link>
          <Link href="/visualize" className="flex items-center justify-center gap-3 rounded-xl border border-slate-500/60 bg-white/5 px-7 py-4 font-semibold text-white transition hover:border-cyan-300/60 hover:bg-white/10">
            <PanelsTopLeft size={20} aria-hidden="true" /> Visualize PDF
          </Link>
        </div>
        <ul className="mt-6 flex flex-wrap justify-center gap-x-5 gap-y-2 text-xs text-slate-300 sm:text-sm">
          {["First page free", "No sign-up required", "Secure processing"].map((label, index) => {
            const Icon = index === 2 ? ShieldCheck : Check;
            return <li key={label} className="flex items-center gap-1.5"><Icon size={16} className="text-cyan-400" aria-hidden="true" />{label}</li>;
          })}
        </ul>
        <p className="mt-10 flex flex-wrap items-center justify-center gap-2 text-sm text-slate-400">
          Need translation credits for your team?
          <Link href="/enterprise" className="inline-flex items-center gap-1.5 font-medium text-cyan-300 hover:underline">
            Join the Enterprise waitlist <ArrowRight size={16} aria-hidden="true" />
          </Link>
        </p>
      </section>

      <section className="mx-auto max-w-6xl border-t border-white/10 px-6 py-16 sm:py-20">
        <h2 className="text-center text-3xl font-semibold tracking-tight text-white sm:text-4xl">How it works</h2>
        <ol className="mt-10 grid gap-9 md:grid-cols-3">
          {steps.map(({ icon: Icon, title, detail }, index) => (
            <li key={title}>
              <div className="flex items-center gap-3 text-cyan-300">
                <Icon size={24} aria-hidden="true" />
                <span className="text-xs font-semibold uppercase tracking-widest">Step {index + 1}</span>
              </div>
              <h3 className="mb-2 mt-4 text-xl font-semibold text-white">{title}</h3>
              <p className="leading-relaxed text-slate-400">{detail}</p>
            </li>
          ))}
        </ol>
        <div className="mt-12 flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-slate-800 bg-slate-900/60 p-6">
          <div>
            <h3 className="text-lg font-semibold text-white">Turn an English PDF into a visual summary</h3>
            <p className="mt-1 text-sm text-slate-400">Visualize up to 20 pages for free with Google Gemini.</p>
          </div>
          <Link href="/visualize" className="inline-flex items-center gap-2 font-medium text-cyan-300 hover:underline">
            Visualize PDF <ArrowRight size={18} aria-hidden="true" />
          </Link>
        </div>
      </section>
    </div>
  );
}
