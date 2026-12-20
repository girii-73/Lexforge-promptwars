import type { Metadata } from "next";
import React from "react";
import { AnalyzePageClient } from "@/components/AnalyzePageClient";

export const metadata: Metadata = {
  title: "Analyze Feature",
  description:
    "Run the 3-step cross-jurisdictional regulatory conflict analyzer and inspect verbatim proofs, workarounds, specs, and simulated amendment diffs.",
};

export default function AnalyzePage() {
  return <AnalyzePageClient />;
}
