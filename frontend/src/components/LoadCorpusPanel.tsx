"use client";

import React, { useRef, useState } from "react";
import { resetStarterCorpus, uploadCorpusFiles } from "@/lib/api";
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
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [showSources, setShowSources] = useState(false);

  const handleUpload = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    const files = fileInputRef.current?.files;
    if (!files || files.length === 0) {
      setErrorMsg("Choose at least one .json, .md, .txt, .html, or text-based .pdf file.");
      return;
    }
    setUploading(true);
    setErrorMsg(null);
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
      setErrorMsg(err instanceof Error ? err.message : "Corpus upload failed.");
    } finally {
      setUploading(false);
    }
  };

  const handleReset = async () => {
    setUploading(true);
    setErrorMsg(null);
    setStatusMsg(null);
    try {
      const next = await resetStarterCorpus();
      onCorpusUpdated(next);
      setStatusMsg(
        `Restored starter corpus (${next.corpus_section_count} official verified sections).`
      );
    } catch (err: unknown) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to restore starter corpus.");
    } finally {
      setUploading(false);
    }
  };

  return (
    <section className="card" aria-labelledby="corpus-heading">
      <div className="section-header">
        <div>
          <h2 id="corpus-heading">Load Corpus &amp; Provenance</h2>
          <p className="muted">
            Every legal claim is gated strictly against this active corpus. Zero law text exists in
            prompts or code.
          </p>
        </div>
        <div className="trace-meta">
          <span className="pill">Source: {config.corpus_source}</span>
          <span className="pill">{config.corpus_section_count} sections</span>
        </div>
      </div>

      <form onSubmit={handleUpload} className="corpus-upload-row">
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
              setErrorMsg(null);
            }}
            disabled={isBusy || uploading}
          />
        </div>
        <div className="form-actions">
          <button
            type="submit"
            className="btn-secondary"
            disabled={isBusy || uploading || selectedCount === 0}
          >
            {uploading ? "Ingesting corpus..." : "Load Uploaded Corpus"}
          </button>
          <button
            type="button"
            className="btn-secondary"
            onClick={handleReset}
            disabled={isBusy || uploading}
          >
            Restore Starter Corpus
          </button>
          <button
            type="button"
            className="btn-secondary"
            aria-expanded={showSources}
            aria-controls="corpus-attributions-list"
            onClick={() => setShowSources((p) => !p)}
          >
            {showSources
              ? "Hide Official Sources"
              : `Inspect Sources (${config.attributions.length})`}
          </button>
        </div>
      </form>

      {statusMsg && (
        <div role="status" className="disclaimer-banner" style={{ marginTop: "0.75rem" }}>
          {statusMsg}
        </div>
      )}
      {errorMsg && (
        <div role="alert" className="alert-error" style={{ marginTop: "0.75rem" }}>
          {errorMsg}
        </div>
      )}

      {showSources && (
        <div
          id="corpus-attributions-list"
          className="accordion-panel"
          style={{ marginTop: "0.75rem" }}
        >
          <ul className="citation-list">
            {config.attributions.map((attr) => (
              <li key={`${attr.instrument}-${attr.source_url}`} className="citation-row">
                <div>
                  <strong>[{attr.jurisdiction}]</strong> {attr.instrument}
                  <div className="field-hint">{attr.attribution}</div>
                </div>
                {attr.source_url.startsWith("http") ? (
                  <a
                    href={attr.source_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="source-link"
                  >
                    Official source
                  </a>
                ) : (
                  <span className="pill">{attr.source_url}</span>
                )}
              </li>
            ))}
          </ul>
        </div>
      )}
    </section>
  );
}
