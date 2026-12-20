"use client";

import React from "react";
import { ErrorState } from "@/components/ui";
import { toFriendlyError } from "@/lib/errors";

export default function GlobalErrorPage({
  error,
  reset,
}: {
  error: Error & { digest?: string };
  reset: () => void;
}) {
  return (
    <div className="page-shell">
      <main id="main-content" className="main-wrap" tabIndex={-1}>
        <ErrorState
          error={toFriendlyError(error, "config")}
          onRetry={reset}
          retryLabel="Try again"
        />
      </main>
    </div>
  );
}
