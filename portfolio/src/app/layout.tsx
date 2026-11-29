import type { Metadata } from "next";
import { Inter, Playfair_Display } from "next/font/google";
import { Analytics } from "@vercel/analytics/react";
import "./globals.css";
import "./design-refinements.css";
import "./dropdowns.css";

const inter = Inter({
  subsets: ["latin"],
  variable: "--font-inter",
});

const playfair = Playfair_Display({
  subsets: ["latin"],
  variable: "--font-playfair",
  style: ["normal", "italic"],
});

export const metadata: Metadata = {
  metadataBase: new URL("https://kevanwee.vercel.app"),
  title: "Kevan Wee — Computing & Law · LegalTech",
  description:
    "Kevan Wee - Computing & Law at SMU. Building technology at the intersection of law and software.",
  keywords: [
    "Kevan Wee",
    "Computing Law",
    "SMU",
    "LegalTech",
    "LegalOps",
    "Legal AI",
    "Singapore",
  ],
  authors: [{ name: "Kevan Wee" }],
  alternates: {
    canonical: "/",
  },
  openGraph: {
    title: "Kevan Wee — Computing & Law · LegalTech",
    description:
      "Computing & Law at SMU. Building technology at the intersection of law and software.",
    url: "/",
    siteName: "Kevan Wee",
    locale: "en_SG",
    type: "website",
  },
  twitter: {
    card: "summary_large_image",
    title: "Kevan Wee — Computing & Law · LegalTech",
    description:
      "Computing & Law at SMU. Building technology at the intersection of law and software.",
  },
  icons: {
    icon: "/cloud-chibi.png",
    shortcut: "/cloud-chibi.png",
    apple: "/cloud-chibi.png",
  },
  verification: {
    google: "google7f96513fc0efb233",
  },
};

const RECORD_GATE = `(function(){var d=document.documentElement;try{var p=new URLSearchParams(location.search),seen=false;
try{seen=sessionStorage.getItem("adventure-record-seen")==="1"}catch(e){}
var skip=(p.has("portfolio")||location.hash.length>1||navigator.webdriver||seen)&&!p.has("record");
d.dataset.record=skip?"skip":"open";
if(!skip){var l=document.createElement("link");l.rel="preload";l.as="image";l.href="/friend-areas/forestclearing.png";l.fetchPriority="high";document.head.appendChild(l)}
}catch(e){d.dataset.record="open"}})();`;

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    // data-record is set before first paint (below), so it differs from the server render by design.
    <html lang="en" className={`${inter.variable} ${playfair.variable}`} suppressHydrationWarning>
      <head>
        {/* Decide before paint whether the Adventure Record shows (components/AdventureRecord.tsx), so neither
            the record nor the page flashes: skipped for deep links, ?portfolio, automated browsers or a
            session that has seen it; ?record forces it. */}
        <script dangerouslySetInnerHTML={{ __html: RECORD_GATE }} />
        {/* Without scripts the record could not be dismissed, so it does not show at all. */}
        <noscript><style>{".adv-overlay{display:none}"}</style></noscript>
      </head>
      <body className="bg-cream-50 text-warm-800 font-sans">
        {children}
        <Analytics />
      </body>
    </html>
  );
}
