import Link from "next/link";
import React from "react";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteNav } from "@/components/SiteNav";
import { Badge, Card } from "@/components/ui";

export default function NotFoundPage() {
  return (
    <div className="page-shell">
      <SiteNav engineStatus="online" />
      <main id="main-content" className="main-wrap" tabIndex={-1}>
        <Card tone="yellow">
          <div className="stack">
            <Badge tone="conflict">404 NOT FOUND</Badge>
            <h1 style={{ fontSize: "clamp(2rem, 5vw, 3.5rem)" }}>
              That route is not in the corpus.
            </h1>
            <p className="secondary reading-copy">
              Head back to the landing page or open the 3-step analyzer.
            </p>
            <div className="row-wrap">
              <Link href="/" className="nb-btn nb-btn-primary">
                Back to home
              </Link>
              <Link href="/analyze" className="nb-btn nb-btn-secondary">
                Open analyzer
              </Link>
            </div>
          </div>
        </Card>
      </main>
      <SiteFooter />
    </div>
  );
}
