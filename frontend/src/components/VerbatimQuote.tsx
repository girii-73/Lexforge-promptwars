"use client";

import React from "react";
import { Button, Chip } from "@/components/ui";
import { ExternalLinkIcon, FileTextIcon } from "@/components/ui/Icons";
import { MAX_PREVIEW_QUOTE_CHARS } from "@/lib/constants";

export interface VerbatimCitationMeta {
  section_id: string;
  jurisdiction: string;
  instrument: string;
  section_number?: string;
  verbatim_quote: string;
  source_url?: string | null;
  char_start?: number;
  char_end?: number;
}

interface VerbatimQuoteProps {
  citation: VerbatimCitationMeta;
  maxChars?: number;
  onViewSection?: (sectionId: string) => void;
}

export function VerbatimQuote({
  citation,
  maxChars = MAX_PREVIEW_QUOTE_CHARS,
  onViewSection,
}: VerbatimQuoteProps) {
  const truncated =
    maxChars > 0 && citation.verbatim_quote.length > maxChars
      ? `${citation.verbatim_quote.slice(0, maxChars).trimEnd()}…`
      : citation.verbatim_quote;
  const hasSpan = typeof citation.char_start === "number" && typeof citation.char_end === "number";
  const hasOfficialUrl =
    typeof citation.source_url === "string" && citation.source_url.startsWith("http");

  return (
    <figure className="verbatim-box">
      <figcaption className="verbatim-head">
        <div className="row-wrap">
          <span>EXACT CORPUS TEXT</span>
          <Chip meta={citation.section_number}>
            {citation.jurisdiction} · {citation.section_id}
          </Chip>
        </div>
        {hasSpan && (
          <span>
            chars {citation.char_start}–{citation.char_end}
          </span>
        )}
      </figcaption>
      <blockquote className="verbatim-quote">&ldquo;{truncated}&rdquo;</blockquote>
      <div className="verbatim-foot">
        <span>{citation.instrument}</span>
        <div className="row-wrap">
          {onViewSection && (
            <Button variant="ghost" size="sm" onClick={() => onViewSection(citation.section_id)}>
              <FileTextIcon size={13} />
              <span>View full section</span>
            </Button>
          )}
          {hasOfficialUrl && citation.source_url && (
            <a
              href={citation.source_url}
              target="_blank"
              rel="noopener noreferrer"
              className="source-link"
            >
              <span>Official source</span>
              <ExternalLinkIcon size={12} />
            </a>
          )}
        </div>
      </div>
    </figure>
  );
}
