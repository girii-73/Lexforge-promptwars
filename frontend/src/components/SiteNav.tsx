"use client";

import Link from "next/link";
import React, { useState } from "react";
import { EngineStatusPill } from "@/components/StatusBadge";
import { Button, Drawer } from "@/components/ui";
import { ExternalLinkIcon, MenuIcon } from "@/components/ui/Icons";
import type { EngineStatus } from "@/hooks/useEngineHealth";
import { GITHUB_REPO_URL } from "@/lib/constants";

interface SiteNavProps {
  engineStatus: EngineStatus;
}

export function SiteNav({ engineStatus }: SiteNavProps) {
  const [menuOpen, setMenuOpen] = useState(false);

  return (
    <>
      <header className="site-nav">
        <div className="site-nav-inner">
          <div className="brand-stack">
            <Link href="/" className="brand-link" aria-label="LexForge home">
              LexForge
            </Link>
            <p className="brand-credit">
              Developed by{" "}
              <a
                href="https://github.com/girii-73"
                target="_blank"
                rel="noopener noreferrer"
                aria-label="Giri on GitHub (opens in a new tab)"
                className="brand-credit-link"
              >
                Giri
              </a>
            </p>
          </div>

          <nav aria-label="Primary navigation" className="nav-links">
            <Link href="/#how-it-works" className="nav-link">
              How it works
            </Link>
            <Link href="/analyze" className="nav-link">
              Try it
            </Link>
            <a
              href={GITHUB_REPO_URL}
              target="_blank"
              rel="noopener noreferrer"
              className="nav-link"
            >
              <span>GitHub</span>
              <ExternalLinkIcon size={13} />
            </a>
          </nav>

          <div className="nav-right">
            <EngineStatusPill status={engineStatus} />
            <Button
              variant="secondary"
              size="sm"
              className="mobile-menu-btn"
              aria-label="Open menu"
              aria-expanded={menuOpen}
              onClick={() => setMenuOpen(true)}
            >
              <MenuIcon size={18} />
              <span>Menu</span>
            </Button>
          </div>
        </div>
      </header>

      <Drawer
        open={menuOpen}
        onClose={() => setMenuOpen(false)}
        title="Navigation"
        subtitle="LexForge"
      >
        <nav aria-label="Mobile navigation" className="mobile-drawer-links">
          <Link href="/" className="nb-btn nb-btn-secondary" onClick={() => setMenuOpen(false)}>
            Home
          </Link>
          <Link
            href="/#how-it-works"
            className="nb-btn nb-btn-secondary"
            onClick={() => setMenuOpen(false)}
          >
            How it works
          </Link>
          <Link
            href="/analyze"
            className="nb-btn nb-btn-primary"
            onClick={() => setMenuOpen(false)}
          >
            Try LexForge
          </Link>
          <a
            href={GITHUB_REPO_URL}
            target="_blank"
            rel="noopener noreferrer"
            className="nb-btn nb-btn-secondary"
            onClick={() => setMenuOpen(false)}
          >
            <span>GitHub</span>
            <ExternalLinkIcon size={14} />
          </a>
        </nav>
      </Drawer>
    </>
  );
}
