"use client";

import React, { useRef, useState } from "react";
import { Badge, Button, Drawer, ErrorState } from "@/components/ui";
import {
  CheckCircleIcon,
  DatabaseIcon,
  ExternalLinkIcon,
  RefreshIcon,
  UploadIcon,
} from "@/components/ui/Icons";
import { resetStarterCorpus, uploadCorpusFiles } from "@/lib/api";
import { MAX_UPLOAD_SIZE_LABEL } from "@/lib/constants";
import { toFriendlyError, type FriendlyError } from "@/lib/errors";
import type { ConfigResponse } from "@/types/lexforge";

interface LoadCorpusPanelProps {
  config: ConfigResponse;
  isBusy: boolean;
  onCorpusUpdated: (nextConfig: ConfigResponse) => void;
}

export function LoadCorpusPanel({ config, isBusy, onCorpusUpdated }: LoadCorpusPanelProps) {
  const fileInputRef = useRef<HTMLInputElement | null>(null);
  const [selectedCount, setSelectedCount] = useState(0);
  const [uploading, setUploading] = useState(false);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);
  const [errorObj, setErrorObj] = useState<FriendlyError | null>(null);
  const [drawerMode, setDrawerMode] = useState<"closed" | "upload" | "sources">("closed");

  const handleUpload = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const files = fileInputRef.current?.files;
    if (!files || files.length === 0) {
      setErrorObj({
        title: "No corpus file selected",
        message: "Choose at least one .json, .md, .txt, .html, or text-based .pdf file.",
        action: "Pick a file above, then click Load Uploaded Corpus.",
        technicalDetails: "Client-side validation: files.length === 0",
      });
      return;
    }
    setUploading(true);
    setErrorObj(null);
    setStatusMsg(null);
    try {
      const next = await uploadCorpusFiles(Array.from(files));
      onCorpusUpdated(next);
      setStatusMsg(
        `Loaded ${next.corpus_section_count} section(s) from uploaded corpus (${next.jurisdictions.map((j) => j.code).join(", ")}).`
      );
      if (fileInputRef.current) fileInputRef.current.value = "";
      setSelectedCount(0);
    } catch (err: unknown) {
      setErrorObj(toFriendlyError(err, "upload"));
    } finally {
      setUploading(false);
    }
  };

  const handleReset = async () => {
    setUploading(true);
    setErrorObj(null);
    setStatusMsg(null);
    try {
      const next = await resetStarterCorpus();
      onCorpusUpdated(next);
      setStatusMsg(
        `Restored starter corpus (${next.corpus_section_count} official verified sections).`
      );
    } catch (err: unknown) {
      setErrorObj(toFriendlyError(err, "reset"));
    } finally {
      setUploading(false);
    }
  };

  return (
    <>
      <section className="corpus-strip" aria-label="Active regulatory corpus">
        <div className="corpus-strip-meta">
          <Badge tone="cyan" icon={<DatabaseIcon size={13} />}>
            Corpus
          </Badge>
          <span>{config.corpus_source}</span>
          <Badge tone="compatible" icon={<CheckCircleIcon size={13} />}>
            {config.corpus_section_count} sections
          </Badge>
        </div>

        <div className="row-wrap">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setDrawerMode("upload")}
            disabled={isBusy || uploading}
          >
            <UploadIcon size={14} />
            <span>Load corpus</span>
          </Button>
          <Button variant="ghost" size="sm" onClick={() => setDrawerMode("sources")}>
            Inspect sources ({config.attributions.length})
          </Button>
        </div>
      </section>

      {statusMsg && drawerMode === "closed" && (
        <div
          role="status"
          className="nb-badge nb-badge-compatible"
          style={{ padding: "0.6rem 0.9rem" }}
        >
          <CheckCircleIcon size={14} />
          <span>{statusMsg}</span>
        </div>
      )}

      {errorObj && drawerMode === "closed" && (
        <ErrorState error={errorObj} onRetry={handleReset} retryLabel="Restore starter corpus" />
      )}

      <Drawer
        open={drawerMode === "upload"}
        onClose={() => setDrawerMode("closed")}
        title="Load custom corpus"
        subtitle={`Supports .json, .md, .txt, .html, text .pdf (max ${MAX_UPLOAD_SIZE_LABEL})`}
      >
        <p className="secondary reading-copy">
          Replaces the starter corpus for this session only. Synthetic test fixtures are rejected at
          runtime.
        </p>

        <form onSubmit={handleUpload} className="stack">
          <div className="form-field">
            <label htmlFor="corpus-file-input">
              Upload custom corpus (.json, .md, .txt, .html, text .pdf)
            </label>
            <input
              ref={fileInputRef}
              id="corpus-file-input"
              type="file"
              multiple
              accept=".json,.md,.txt,.html,.htm,.pdf"
              onChange={(e) => {
                setSelectedCount(e.target.files?.length ?? 0);
                setErrorObj(null);
              }}
              disabled={isBusy || uploading}
            />
          </div>
          <div className="row-wrap">
            <Button
              type="submit"
              variant="primary"
              disabled={isBusy || uploading || selectedCount === 0}
            >
              <UploadIcon size={14} />
              <span>{uploading ? "Ingesting corpus…" : "Load Uploaded Corpus"}</span>
            </Button>
            <Button variant="secondary" onClick={handleReset} disabled={isBusy || uploading}>
              <RefreshIcon size={14} />
              <span>Restore Starter Corpus</span>
            </Button>
          </div>
        </form>

        {statusMsg && (
          <div
            role="status"
            className="nb-badge nb-badge-compatible"
            style={{ padding: "0.6rem 0.9rem", whiteSpace: "normal" }}
          >
            <CheckCircleIcon size={14} />
            <span>{statusMsg}</span>
          </div>
        )}

        {errorObj && <ErrorState error={errorObj} />}
      </Drawer>

      <Drawer
        open={drawerMode === "sources"}
        onClose={() => setDrawerMode("closed")}
        title="Corpus provenance & sources"
        subtitle={`${config.corpus_source} · ${config.corpus_section_count} section(s)`}
      >
        <div className="stack-sm">
          {config.attributions.map((attr) => (
            <div key={`${attr.instrument}-${attr.source_url}`} className="item-card">
              <div className="item-card-head">
                <Badge tone="cyan">{attr.jurisdiction}</Badge>
                {attr.source_url.startsWith("http") && (
                  <a
                    href={attr.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="source-link"
                  >
                    <span>Official source</span>
                    <ExternalLinkIcon size={12} />
                  </a>
                )}
              </div>
              <strong>{attr.instrument}</strong>
              <p className="muted">{attr.attribution}</p>
            </div>
          ))}
        </div>
      </Drawer>
    </>
  );
}
