import type { Metadata } from "next";
import React from "react";
import "./globals.css";

export const metadata: Metadata = {
  title: "LexForge — Cross-Jurisdictional Regulatory Conflict Resolver",
  description:
    "Multi-agent legal engineering system mapping proposed product features across global regulations and sectors.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body>{children}</body>
    </html>
  );
}
