import Link from "next/link";
import { ArrowRight, Globe, Linkedin, ScanText, Columns2, FileCheck2 } from "lucide-react";
import { InfoPage, PageIntro } from "@/components/PageIntro";

export const metadata = { title: "About" };

const features = [
  {
    icon: ScanText,
    title: "Read scanned pages",
    text: "Sarvam AI reads and translates text from scans. Clear, straight scans give the best results.",
  },
  {
    icon: Columns2,
    title: "Compare the layout",
    text: "Check headings, tables and images in the translation alongside the original PDF.",
  },
  {
    icon: FileCheck2,
    title: "Preview before paying",
    text: "Review the first page for free and see the price before translating more pages.",
  },
];

export default function AboutPage() {
  return (
    <InfoPage>
      <PageIntro title="About" accent="LipiTranslate.in">
        LipiTranslate.in is a PDF translation platform for students, professionals and teams working across Gujarati, Hindi, Marathi and English.
      </PageIntro>

      <p className="mx-auto max-w-2xl text-pretty text-base leading-7 text-slate-300 sm:text-center">
        Upload a textbook, a report or a scanned government notice. LipiTranslate.in translates the text while keeping as much of the original layout as possible. The free first-page preview lets you check the wording and formatting before you pay.
      </p>

      <section
        aria-label="Translation features"
        className="rounded-2xl border border-cyan-300/20 bg-cyan-400/5 px-5 py-6 sm:px-7 sm:py-8"
      >
        <div className="grid gap-6 md:grid-cols-3 md:gap-8">
          {features.map(({ icon: Icon, title, text }) => (
            <div key={title} className="grid grid-cols-[auto_1fr] items-start gap-3 md:block md:text-center">
              <Icon className="mt-0.5 text-cyan-300 md:mx-auto md:mb-3" aria-hidden="true" />
              <div>
                <h2 className="text-lg font-semibold text-white">{title}</h2>
                <p className="mt-1 text-sm leading-6 text-slate-300 md:mt-2">{text}</p>
              </div>
            </div>
          ))}
        </div>
        <div className="mt-7 text-center">
          <Link href="/convert" className="inline-flex items-center gap-2 rounded-xl bg-cyan-400 px-6 py-3 font-semibold text-slate-950 transition hover:bg-cyan-300">
            Try the free preview <ArrowRight size={18} aria-hidden="true" />
          </Link>
        </div>
      </section>

      <section className="grid grid-cols-[auto_1fr] items-center gap-x-4 gap-y-3 sm:gap-x-5">
        <div aria-hidden="true" className="grid h-12 w-12 place-items-center rounded-full bg-cyan-400/10 font-semibold text-cyan-300 sm:h-16 sm:w-16 sm:text-xl">
          HS
        </div>
        <div>
          <h2 className="text-xl font-semibold text-white">Hemant Solanki</h2>
          <p className="text-sm text-cyan-300">Founder of LipiTranslate.in</p>
        </div>
        <p className="col-span-2 max-w-2xl leading-7 text-slate-300 sm:col-span-1 sm:col-start-2">
          Hemant founded LipiTranslate.in to make documents easier to read in your preferred language. You can connect with him to share feedback or discuss a collaboration.
        </p>
        <div className="col-span-2 flex gap-6 text-sm sm:col-span-1 sm:col-start-2">
          <a className="flex items-center gap-2 py-2 hover:text-cyan-300" href="https://www.linkedin.com/in/hemant-solanki-366462199/">
            <Linkedin size={17} className="text-cyan-300" aria-hidden="true" /> LinkedIn
          </a>
          <a className="flex items-center gap-2 py-2 hover:text-cyan-300" href="https://my-portfolio2-peach-six.vercel.app/">
            <Globe size={17} className="text-cyan-300" aria-hidden="true" /> Portfolio
          </a>
        </div>
      </section>
    </InfoPage>
  );
}
