import type { Metadata } from "next";
import { Inter } from "next/font/google";
import "./globals.css";
import "./theme.css";
import Navbar from "@/components/Navbar";
import Footer from "@/components/Footer";
import VisitTracker from "@/components/VisitTracker";
import FaqOrb from "@/components/FaqOrb";
import Script from "next/script";


const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

/* ================= SEO METADATA ================= */

export const metadata: Metadata = {
  title: {
    default: "Free PDF Translator | Gujarati, Hindi & Marathi OCR",
    template: "%s | LipiTranslate.in",
  },
  description:
    "Free Translate PDFs and scanned documents using OCR. LipiTranslate supports Hindi, Marathi, Gujarati and English with fast AI-powered translation.",
  keywords: [
    "pdf translator",
    "ocr pdf translation",
    "hindi pdf to english",
    "marathi pdf translator",
    "gujarati pdf to english",
    "scan pdf translate",
    "ai pdf translator india",
    "free pdf translator",
    "pdf translate online",
    "gujarati to english pdf translator",
    "hindi to english pdf translate",
    "marathi pdf translator",
    "ocr scanned pdf translation",
    "indian language pdf translator",
    "government pdf translate",
    "ncert pdf translate",
  ],
  alternates: {
    canonical: "https://www.lipitranslate.in/",
  },
  openGraph: {
    title: "LipiTranslate – PDF & OCR Translator",
    description:
      "Translate PDFs & scanned documents in Hindi, Marathi, Gujarati & English using AI-powered OCR.",
    url: "https://www.lipitranslate.in/",
    siteName: "LipiTranslate.in",
    type: "website",
    locale: "en_IN",
    images: [
      {
        url: "/lipitranslate-share.png",
        width: 1254,
        height: 1254,
        alt: "LipiTranslate",
      },
    ],
  },
  twitter: {
    card: "summary_large_image",
    title: "LipiTranslate – PDF & OCR Translator",
    description:
      "AI-powered PDF & OCR translation for Hindi, Marathi, Gujarati & English.",
    images: ["/lipitranslate-share.png"],
  },
  icons: {
    icon: [{ url: "/lipitranslate-logo.png", type: "image/png" }],
    apple: [{ url: "/lipitranslate-logo.png", type: "image/png" }],
  },
  metadataBase: new URL("https://www.lipitranslate.in"),
};

/* ================= ROOT LAYOUT ================= */


export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en" suppressHydrationWarning>
      <head>
        {/* Resolve the device preference before the first paint. */}
        <script dangerouslySetInnerHTML={{ __html: `
          (() => {
            const root = document.documentElement;
            let choice = "system";
            try {
              const saved = localStorage.getItem("lipi-theme");
              if (saved === "dark" || saved === "light") choice = saved;
            } catch {}
            root.dataset.preference = choice;
            root.dataset.theme = choice === "system"
              ? (matchMedia("(prefers-color-scheme: dark)").matches ? "dark" : "light")
              : choice;
          })();
        ` }} />
      </head>
      <body
        className={`${inter.variable} bg-[#020617] text-gray-200 antialiased`}
      >
        {/* Google Tag Manager / Google Analytics container */}
        <Script
          id="google-tag-manager"
          src="https://www.googletagmanager.com/gtm.js?id=GTM-56C75HQ3"
          strategy="afterInteractive"
        />
        <Script
          id="google-tag-data-layer"
          strategy="afterInteractive"
        >
          {`window.dataLayer = window.dataLayer || [];
function gtag(){dataLayer.push(arguments);}
gtag('js', new Date());`}
        </Script>

        {/* Razorpay SDK */}
        <Script
          src="https://checkout.razorpay.com/v1/checkout.js"
          strategy="afterInteractive"
        />

        <Navbar />
        <VisitTracker />

        <main className="pt-20 min-h-screen">
          {children}
        </main>

        <Footer />
        <FaqOrb />
      </body>
    </html>
  );
}
