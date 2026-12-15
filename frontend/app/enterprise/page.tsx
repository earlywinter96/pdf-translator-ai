import EnterpriseAccess from "@/components/EnterpriseAccess";

export const metadata = {
  title: "Enterprise access",
  description: "Register your interest in LipiTranslate.in Enterprise.",
};

export default function EnterprisePage() {
  return <main className="min-h-[calc(100vh-5rem)] bg-gradient-to-br from-[#020617] to-black px-6 py-16">
    <div className="mx-auto max-w-4xl"><a href="/" className="text-sm text-gray-400 hover:text-cyan-300">← Back to LipiTranslate.in</a><div className="mx-auto mt-12 max-w-2xl"><EnterpriseAccess /></div></div>
  </main>;
}

