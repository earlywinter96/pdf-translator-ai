import Link from "next/link";
import { InfoPage, PageIntro } from "@/components/PageIntro";

export const metadata = { title: "Privacy Policy" };

const sections = [
  ["Your PDF and extracted text", "We process your PDF to identify its language, read its contents, estimate the price and generate your preview and translated document. Sarvam AI handles translation and reads scanned pages using OCR. If you choose Visualize PDF, Google Gemini processes the document for that feature."],
  ["Temporary storage and deletion", "We temporarily store uploads and generated files so you can compare and download them. Scheduled cleanup removes these working files. Download your result when it’s ready, as the link can expire."],
  ["Quality monitoring", "To check translation quality and investigate problems, our team may receive copies of the original and translated first pages through a third-party monitoring channel. The automatic cleanup of working files does not cover those copies."],
  ["Site activity", "We use analytics and error reports to understand how people use LipiTranslate.in and where previews or downloads fail. Reports may include file names, page counts, language choices, device type and approximate location."],
  ["Payments", "Razorpay processes payments. We use order details, payment identifiers and verification status to unlock the translation you purchased."],
  ["Enterprise access", "When you register for Enterprise access, we save your email address and sign-in details to manage access and send launch updates. Contact us if you want to leave the waitlist."],
];

export default function PrivacyPage() {
  return (
    <InfoPage>
      <PageIntro title="Privacy" accent="Policy">
        How LipiTranslate.in handles your documents and account information.
      </PageIntro>
      <div className="mx-auto max-w-2xl">
        <p className="mb-2 text-sm text-slate-400">Last updated 29 December 2026</p>
        {sections.map(([heading, text]) => (
          <section key={heading} className="border-b border-white/10 py-5">
            <h2 className="mb-2 text-lg font-semibold text-white">{heading}</h2>
            <p className="leading-7 text-slate-300">{text}</p>
          </section>
        ))}
        <p className="pt-6 text-slate-300">For privacy questions or deletion requests, <Link href="/contact" className="text-cyan-300 underline underline-offset-4">contact us</Link>.</p>
      </div>
    </InfoPage>
  );
}
