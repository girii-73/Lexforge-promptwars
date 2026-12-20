"use client";

import React, { useState } from "react";
import { Badge, Button, Chip } from "@/components/ui";
import { AlertTriangleIcon } from "@/components/ui/Icons";
import type { SpecDiff } from "@/types/lexforge";

interface DiffRow {
  kind: "add" | "del" | "mod" | "same";
  marker: string;
  label: string;
  text: string;
}

function buildRows(diff: SpecDiff): { unified: DiffRow[]; left: DiffRow[]; right: DiffRow[] } {
  const unified: DiffRow[] = [];
  const left: DiffRow[] = [];
  const right: DiffRow[] = [];

  for (const id of diff.resolved_conflict_ids) {
    const r: DiffRow = { kind: "del", marker: "-", label: "RESOLVED CONFLICT", text: id };
    unified.push(r);
    left.push(r);
    right.push({ kind: "same", marker: " ", label: "REMOVED IN v2", text: "—" });
  }
  for (const id of diff.changed_conflict_ids) {
    unified.push({ kind: "mod", marker: "~", label: "CHANGED CONFLICT", text: id });
    left.push({ kind: "mod", marker: "~", label: "CHANGED CONFLICT (v1)", text: id });
    right.push({ kind: "mod", marker: "~", label: "CHANGED CONFLICT (v2)", text: id });
  }
  for (const id of diff.new_conflict_ids) {
    const r: DiffRow = { kind: "add", marker: "+", label: "NEW CONFLICT", text: id };
    unified.push(r);
    left.push({ kind: "same", marker: " ", label: "NOT IN v1", text: "—" });
    right.push(r);
  }
  for (const id of diff.new_requirement_ids) {
    const r: DiffRow = { kind: "add", marker: "+", label: "NEW REQUIREMENT", text: id };
    unified.push(r);
    left.push({ kind: "same", marker: " ", label: "NOT IN v1", text: "—" });
    right.push(r);
  }
  for (const id of diff.modified_requirement_ids) {
    unified.push({ kind: "mod", marker: "~", label: "MODIFIED REQ", text: id });
    left.push({ kind: "mod", marker: "~", label: "MODIFIED REQ (v1)", text: id });
    right.push({ kind: "mod", marker: "~", label: "MODIFIED REQ (v2)", text: id });
  }
  for (const id of diff.unchanged_requirement_ids) {
    const r: DiffRow = { kind: "same", marker: "=", label: "UNCHANGED", text: id };
    unified.push(r);
    left.push(r);
    right.push(r);
  }

  return { unified, left, right };
}

export function DiffViewer({ diff }: { diff: SpecDiff }) {
  const [mode, setMode] = useState<"unified" | "side">("unified");
  const rows = buildRows(diff);

  return (
    <div className="stack-sm">
      <div className="item-card-head">
        <div className="row-wrap">
          <Badge tone="warning" icon={<AlertTriangleIcon size={13} />}>
            SIMULATED AMENDMENT
          </Badge>
          <strong>
            Spec v{diff.from_version} &rarr; v{diff.to_version}
          </strong>
        </div>
        <div className="row-wrap" role="group" aria-label="Diff layout">
          <Button
            variant={mode === "unified" ? "primary" : "secondary"}
            size="sm"
            aria-pressed={mode === "unified"}
            onClick={() => setMode("unified")}
          >
            Unified
          </Button>
          <Button
            variant={mode === "side" ? "primary" : "secondary"}
            size="sm"
            aria-pressed={mode === "side"}
            onClick={() => setMode("side")}
          >
            Side-by-side
          </Button>
        </div>
      </div>

      <p className="secondary reading-copy">{diff.summary}</p>
      <div className="row-wrap">
        {diff.impacted_section_ids.map((sid) => (
          <Chip key={sid}>Impacted: {sid}</Chip>
        ))}
      </div>

      <div className="diff-box">
        {mode === "unified" ? (
          <div>
            {rows.unified.map((r, i) => (
              <div key={`u-${i}`} className={`diff-row diff-row-${r.kind}`}>
                <strong aria-hidden="true">{r.marker}</strong>
                <span>
                  <strong>{r.label}:</strong> {r.text}
                </span>
              </div>
            ))}
          </div>
        ) : (
          <div>
            <div className="diff-side-pair">
              <div className="diff-row diff-row-same">
                <strong aria-hidden="true">v{diff.from_version}</strong>
                <strong>Spec v{diff.from_version} (Before)</strong>
              </div>
              <div className="diff-row diff-row-same">
                <strong aria-hidden="true">v{diff.to_version}</strong>
                <strong>Spec v{diff.to_version} (After)</strong>
              </div>
            </div>
            {rows.left.map((lRow, i) => {
              const rRow = rows.right[i] ?? {
                kind: "same" as const,
                marker: " ",
                label: "—",
                text: "",
              };
              return (
                <div key={`p-${i}`} className="diff-side-pair">
                  <div className={`diff-row diff-row-${lRow.kind}`}>
                    <strong aria-hidden="true">{lRow.marker}</strong>
                    <span>
                      <strong>{lRow.label}:</strong> {lRow.text}
                    </span>
                  </div>
                  <div className={`diff-row diff-row-${rRow.kind}`}>
                    <strong aria-hidden="true">{rRow.marker}</strong>
                    <span>
                      <strong>{rRow.label}:</strong> {rRow.text}
                    </span>
                  </div>
                </div>
              );
            })}
          </div>
        )}
      </div>
    </div>
  );
}
