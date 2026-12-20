import Link from "next/link";
import React from "react";
import { InfoIcon } from "@/components/ui/Icons";
import { MANDATORY_DISCLAIMER } from "@/lib/api";
import { GITHUB_REPO_URL } from "@/lib/constants";

interface SiteFooterProps {
  disclaimer?: string;
}

export function SiteFooter({ disclaimer }: SiteFooterProps) {
  const currentYear = new Date().getFullYear();

  return (
    <footer className="site-footer">
      <div className="site-footer-inner">
        <div className="footer-disclaimer" role="note" aria-label="Mandatory disclaimer">
          <InfoIcon size={16} />
          <span>{disclaimer ?? MANDATORY_DISCLAIMER}</span>
        </div>
        <div className="footer-row">
          <span className="mono">LexForge · Corpus-grounded drafts only</span>
          <div className="footer-links">
            <Link href="/#how-it-works">How it works</Link>
            <Link href="/analyze">Try LexForge</Link>
            <a href={GITHUB_REPO_URL} target="_blank" rel="noopener noreferrer">
              GitHub
            </a>
          </div>
        </div>
        <div className="footer-credits mono">
          <span className="footer-credit-item">Built for Promptwars SVCT</span>
          <span className="footer-credit-sep" aria-hidden="true">
            ·
          </span>
          <span className="footer-credit-item footer-credit-dev">
            <span>Developed by</span>
            <a
              href="https://github.com/girii-73"
              target="_blank"
              rel="noopener noreferrer"
              aria-label="Giri on GitHub (opens in a new tab)"
              className="footer-credit-link"
            >
              Giri
            </a>
          </span>
          <span className="footer-credit-sep" aria-hidden="true">
            ·
          </span>
          <span className="footer-credit-item">© {currentYear} LexForge</span>
        </div>
      </div>
    </footer>
  );
}
