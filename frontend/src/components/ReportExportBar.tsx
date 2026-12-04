"use client";

import React, { useState } from "react";
import { triggerFileDownload } from "@/lib/api";
import type { AnalysisReport } from "@/types/lexforge";

interface ReportExportBarProps {
  report: AnalysisReport;
}

export function ReportExportBar({ report }: ReportExportBarProps) {
  const [showMarkdown, setShowMarkdown] = useState(false);

  const exportJson = () => {
    triggerFileDownload(
      `${report.report_id}.json`,
      JSON.stringify(report, null, 2),
      "application/json"
    );
  };

  const exportMarkdown = () => {
    triggerFileDownload(
      `${report.report_id}.md`,
      report.markdown_export,
      "text/markdown; charset=utf-8"
    );
  };

  return (
    <section className="card export-bar" aria-labelledby="export-heading">
      <div className="section-header">
        <div>
          <h2 id="export-heading">Export Report ({report.report_id})</h2>
          <p className="muted">
            Download structured JSON or safe Markdown report for engineering and legal review.
          </p>
        </div>

        <div className="export-actions">
          <button type="button" className="btn-primary" onClick={exportJson}>
            Export JSON
          </button>
          <button type="button" className="btn-secondary" onClick={exportMarkdown}>
            Export Markdown
          </button>
          <button
            type="button"
            className="btn-secondary"
            aria-expanded={showMarkdown}
            aria-controls="markdown-preview-region"
            onClick={() => setShowMarkdown((prev) => !prev)}
          >
            {showMarkdown ? "Hide Markdown preview" : "Preview Markdown"}
          </button>
        </div>
      </div>

      {showMarkdown && (
        <div
          id="markdown-preview-region"
          className="markdown-preview"
          role="region"
          aria-label="Markdown report preview"
          tabIndex={0}
        >
          <pre>{report.markdown_export}</pre>
        </div>
      )}
    </section>
  );
}
