export const metadata = {
  title: "Enterprise plans preview",
  description: "Preview the upcoming LipiTranslate.in Enterprise workspace plans.",
};

const plans = [
  {
    name: "Starter workspace",
    description: "For trying team document translation with a small monthly allowance.",
    credits: "Plan details coming soon",
  },
  {
    name: "Team workspace",
    description: "Shared translation credits, consistent terminology, and team access.",
    credits: "Plan details coming soon",
    featured: true,
  },
  {
    name: "Business workspace",
    description: "Higher limits and support for teams translating documents regularly.",
    credits: "Plan details coming soon",
  },
];

export default function EnterprisePlansPage() {
  return (
    <main className="min-h-[calc(100vh-5rem)] bg-gradient-to-br from-[#020617] to-black px-6 py-16">
      <div className="mx-auto max-w-5xl">
        <a href="/enterprise" className="text-sm text-gray-400 transition hover:text-cyan-300">← Back to Enterprise access</a>
        <section className="mt-12 text-center">
          <div className="text-xs font-semibold tracking-[0.24em] text-cyan-300">OWNER PREVIEW</div>
          <h1 className="mt-3 text-4xl font-semibold text-white">LipiTranslate.in Enterprise</h1>
          <p className="mx-auto mt-4 max-w-2xl text-gray-400">
            Preview the upcoming workspace plans. Enterprise billing, credits, and team invitations will be enabled before launch.
          </p>
        </section>
        <section className="mt-12 grid gap-5 md:grid-cols-3" aria-label="Enterprise plan preview">
          {plans.map((plan) => (
            <article key={plan.name} className={`rounded-2xl border p-6 ${plan.featured ? "border-cyan-400/70 bg-cyan-400/10 shadow-xl shadow-cyan-950/30" : "border-white/10 bg-slate-900/70"}`}>
              {plan.featured && <div className="mb-4 text-xs font-semibold tracking-[0.18em] text-cyan-300">RECOMMENDED PREVIEW</div>}
              <h2 className="text-xl font-semibold text-white">{plan.name}</h2>
              <p className="mt-3 min-h-16 text-sm leading-6 text-gray-400">{plan.description}</p>
              <div className="mt-6 rounded-xl border border-white/10 bg-black/20 px-4 py-3 text-sm text-cyan-100">{plan.credits}</div>
              <button disabled className="mt-6 w-full cursor-not-allowed rounded-xl border border-white/10 px-4 py-3 text-sm font-semibold text-gray-500">Launching soon</button>
            </article>
          ))}
        </section>
        <p className="mx-auto mt-8 max-w-2xl text-center text-xs leading-5 text-gray-500">This is a private owner preview. No payment is collected and no Enterprise credits are consumed.</p>
      </div>
    </main>
  );
}
