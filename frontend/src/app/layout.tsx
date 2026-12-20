import type { Metadata } from "next";
import { Space_Grotesk, Space_Mono } from "next/font/google";
import React from "react";
import "./globals.css";

const spaceGrotesk = Space_Grotesk({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700"],
  variable: "--font-space-grotesk",
  display: "swap",
});

const spaceMono = Space_Mono({
  subsets: ["latin"],
  weight: ["400", "700"],
  variable: "--font-space-mono",
  display: "swap",
});

export const metadata: Metadata = {
  metadataBase: new URL("http://localhost:3000"),
  title: {
    default: "LexForge — Cross-Jurisdictional Regulatory Conflict Resolver",
    template: "%s | LexForge",
  },
  description:
    "Multi-agent legal-engineering workspace that maps product features against corpus-only regulations, proves conflicts verbatim, and drafts versioned compliant specs.",
  openGraph: {
    title: "LexForge — Cross-Jurisdictional Regulatory Conflict Resolver",
    description:
      "Corpus-grounded legal engineering: verbatim citations, formal conflict proofs, Rights Guard, and mid-run simulated amendment diffs.",
    type: "website",
    siteName: "LexForge",
  },
  twitter: {
    card: "summary_large_image",
    title: "LexForge — Regulatory Conflict Resolver",
    description:
      "Analyze proposed product features against cross-jurisdictional regulatory corpora with verbatim proofs.",
  },
  robots: {
    index: true,
    follow: true,
  },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" className={`${spaceGrotesk.variable} ${spaceMono.variable}`}>
      <body>{children}</body>
    </html>
  );
}
