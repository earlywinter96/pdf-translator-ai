import { SALES_EMAIL, SUPPORT_EMAIL } from "@/lib/contact";
import { Github, Linkedin, Globe, Mail, Instagram, ArrowUpRight } from "lucide-react";
import { InfoPage, PageIntro } from "@/components/PageIntro";

export const metadata = { title: "Contact" };

const groups = [
  { title: "Company profiles", links: [
    { icon: Linkedin, label: "LipiTranslate.in on LinkedIn", href: "https://www.linkedin.com/company/lipitranslate.in?trk=public_post_follow-view-profile" },
    { icon: Instagram, label: "@lipitranslate.in", href: "https://www.instagram.com/lipitranslate.in/" },
  ] },
  { title: "Founder profiles", links: [
    { icon: Linkedin, label: "Hemant Solanki on LinkedIn", href: "https://www.linkedin.com/in/hemant-solanki-366462199/" },
    { icon: Globe, label: "Hemant’s portfolio", href: "https://my-portfolio2-peach-six.vercel.app/" },
    { icon: Github, label: "GitHub", href: "https://github.com/earlywinter96" },
  ] },
];

export default function ContactPage() {
  return (
    <InfoPage>
      <PageIntro title="Contact" accent="LipiTranslate.in">
        Get help with a translation or payment, share feedback or discuss a partnership.
      </PageIntro>
      <section className="rounded-2xl border border-cyan-300/20 bg-cyan-400/5 px-4 py-7 text-center">
        <h2 className="mb-2 text-sm font-medium text-slate-200">Email support</h2>
        <a href={`mailto:${SUPPORT_EMAIL}`} className="inline-flex max-w-full items-center gap-2 break-all text-base font-semibold text-cyan-300 hover:underline sm:text-2xl">
          <Mail className="hidden sm:block" aria-hidden="true" />{SUPPORT_EMAIL}
        </a>
        <p className="mx-auto mt-3 max-w-lg text-sm leading-6 text-slate-300">For payment issues, include your payment ID. Please leave out passwords, verification codes and sensitive documents.</p>
        <h2 className="mb-2 mt-6 text-sm font-medium text-slate-200">Enterprise access and plan enquiries</h2>
        <a href={`mailto:${SALES_EMAIL}`} className="inline-flex max-w-full items-center gap-2 break-all text-base font-semibold text-cyan-300 hover:underline sm:text-2xl">
          <Mail className="hidden sm:block" aria-hidden="true" />{SALES_EMAIL}
        </a>
      </section>
      <div className="grid gap-8 md:grid-cols-2 md:gap-12">
        {groups.map(({ title, links }) => (
          <section key={title}>
            <h2 className="mb-2 text-lg font-semibold text-white">{title}</h2>
            {links.map(({ icon: Icon, label, href }) => (
              <a key={href} href={href} target="_blank" rel="noopener noreferrer" className="group flex items-center gap-3 border-b border-white/10 py-4 text-sm text-slate-200 transition hover:text-cyan-300">
                <Icon size={19} className="shrink-0 text-cyan-300" aria-hidden="true" />
                {label}
                <ArrowUpRight size={17} className="ml-auto shrink-0 text-slate-400 group-hover:text-cyan-300" aria-hidden="true" />
              </a>
            ))}
          </section>
        ))}
      </div>
    </InfoPage>
  );
}
