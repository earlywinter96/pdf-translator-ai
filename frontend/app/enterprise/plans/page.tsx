import Link from "next/link";
import EnterprisePlans from "@/components/EnterprisePlans";

export const metadata = {
  title: "Enterprise plans preview",
  robots: { index: false, follow: false },
};

export default function EnterprisePlansPage() {
  return (
    <main className="min-h-[calc(100vh-5rem)] bg-gradient-to-br from-[#020617] to-black px-6 py-16">
      <div className="mx-auto max-w-6xl">
        <Link href="/enterprise" className="text-sm text-gray-400 hover:text-cyan-300">← Enterprise access</Link>
        <EnterprisePlans />
      </div>
    </main>
  );
}
