import React from "react";
import { Button } from "@/components/ui/Button";
import { AlertCircleIcon, RefreshIcon } from "@/components/ui/Icons";
import type { FriendlyError } from "@/lib/errors";

export interface ErrorStateProps {
  error: FriendlyError;
  onRetry?: () => void;
  retryLabel?: string;
}

export function ErrorState({ error, onRetry, retryLabel = "Retry" }: ErrorStateProps) {
  return (
    <div className="nb-error" role="alert">
      <div className="nb-error-head">
        <AlertCircleIcon size={20} />
        <div>
          <h3 style={{ marginBottom: "0.25rem" }}>{error.title}</h3>
          <p className="reading-copy">{error.message}</p>
          <p className="secondary reading-copy" style={{ marginTop: "0.25rem", fontWeight: 700 }}>
            {error.action}
          </p>
        </div>
      </div>
      {onRetry && (
        <div>
          <Button variant="secondary" size="sm" onClick={onRetry}>
            <RefreshIcon size={14} />
            <span>{retryLabel}</span>
          </Button>
        </div>
      )}
      <details className="nb-details">
        <summary>Details</summary>
        <pre>{error.technicalDetails}</pre>
      </details>
    </div>
  );
}
