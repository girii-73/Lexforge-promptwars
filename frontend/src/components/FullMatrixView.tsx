"use client";

import React, { useMemo, useState } from "react";
import {
  MatrixRelationBadge,
  ObligationStatusBadge,
  VerbatimVerifiedBadge,
} from "@/components/StatusBadge";
import { Button, Chip, EmptyState, Table } from "@/components/ui";
import { ScaleIcon } from "@/components/ui/Icons";
import { VerbatimQuote } from "@/components/VerbatimQuote";
import type { AnalysisReport } from "@/types/lexforge";

interface FullMatrixViewProps {
  report: AnalysisReport;
  onSelectConflict: (conflictId: string) => void;
  onViewSection: (sectionId: string) => void;
}

export function FullMatrixView({ report, onSelectConflict, onViewSection }: FullMatrixViewProps) {
  const [relationFilter, setRelationFilter] = useState<
    "ALL" | "conflict" | "compatible" | "not_applicable" | "unknown"
  >("ALL");
  const [jurFilter, setJurFilter] = useState<string>("ALL");

  const filteredClause = useMemo(() => {
    if (relationFilter === "ALL") return report.clause_matrix;
    return report.clause_matrix.filter((c) => c.relation === relationFilter);
  }, [report.clause_matrix, relationFilter]);

  const filteredObligations = useMemo(() => {
    if (jurFilter === "ALL") return report.matrix;
    return report.matrix.filter((m) => m.jurisdiction === jurFilter);
  }, [report.matrix, jurFilter]);

  return (
    <div className="stack">
      <div className="stack-sm">
        <div className="item-card-head">
          <h3>Clause &times; Clause Matrix ({report.clause_matrix.length})</h3>
          <select
            aria-label="Filter clause matrix by relation"
            value={relationFilter}
            onChange={(e) =>
              setRelationFilter(
                e.target.value as "ALL" | "conflict" | "compatible" | "not_applicable" | "unknown"
              )
            }
            style={{ width: "auto" }}
          >
            <option value="ALL">All relations</option>
            <option value="conflict">Conflict</option>
            <option value="compatible">Compatible</option>
            <option value="not_applicable">Not applicable</option>
            <option value="unknown">Unknown</option>
          </select>
        </div>

        <div className="row-wrap" role="region" aria-label="Matrix status legend">
          <strong className="mono" style={{ fontSize: "var(--text-xs)" }}>
            Legend:
          </strong>
          <MatrixRelationBadge relation="conflict" />
          <MatrixRelationBadge relation="compatible" />
          <MatrixRelationBadge relation="not_applicable" />
          <MatrixRelationBadge relation="unknown" />
        </div>

        {filteredClause.length === 0 ? (
          <EmptyState
            icon={<ScaleIcon size={22} />}
            title="No clause pairs match"
            description="Reset the filter to view all clause pairs."
          />
        ) : (
          <Table
            ariaLabel="Clause by clause compatibility matrix"
            caption="Pairwise clause compatibility and conflict proof links."
          >
            <thead>
              <tr>
                <th scope="col">Clause A</th>
                <th scope="col">Clause B</th>
                <th scope="col">Relation</th>
                <th scope="col">Proof</th>
              </tr>
            </thead>
            <tbody>
              {filteredClause.map((cell, idx) => (
                <tr key={`${cell.clause_a_id}-${cell.clause_b_id}-${idx}`}>
                  <th scope="row">
                    <span className="mono">{cell.section_a_id}</span>
                    <div className="muted">{cell.jurisdiction_a}</div>
                  </th>
                  <td>
                    <span className="mono">{cell.section_b_id}</span>
                    <div className="muted">{cell.jurisdiction_b}</div>
                  </td>
                  <td>
                    <MatrixRelationBadge relation={cell.relation} />
                  </td>
                  <td>
                    {cell.conflict_id ? (
                      <Button
                        variant="secondary"
                        size="sm"
                        onClick={() => onSelectConflict(cell.conflict_id!)}
                      >
                        View proof
                      </Button>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </Table>
        )}
      </div>

      <div className="stack-sm">
        <div className="item-card-head">
          <h3>Jurisdiction &times; Obligation Matrix ({report.matrix.length})</h3>
          <select
            aria-label="Filter obligation matrix by jurisdiction"
            value={jurFilter}
            onChange={(e) => setJurFilter(e.target.value)}
            style={{ width: "auto" }}
          >
            <option value="ALL">All jurisdictions</option>
            {report.jurisdictions.map((j) => (
              <option key={j} value={j}>
                {j}
              </option>
            ))}
          </select>
        </div>

        <Table
          ariaLabel="Jurisdiction obligation matrix"
          caption="Retrieved statutory obligations with exact verbatim quotes."
        >
          <thead>
            <tr>
              <th scope="col">Region</th>
              <th scope="col">Instrument</th>
              <th scope="col">Verbatim excerpt</th>
              <th scope="col">Posture</th>
            </tr>
          </thead>
          <tbody>
            {filteredObligations.map((row) => (
              <tr key={`${row.jurisdiction}-${row.section_id}-${row.topic}`}>
                <th scope="row">
                  <Chip>{row.jurisdiction}</Chip>
                </th>
                <td>
                  <strong>{row.instrument}</strong>
                  <div className="muted">{row.section_number}</div>
                </td>
                <td>
                  <VerbatimQuote citation={row.citation} onViewSection={onViewSection} />
                </td>
                <td>
                  <div className="stack-sm" style={{ gap: "0.35rem" }}>
                    <ObligationStatusBadge status={row.status} />
                    <VerbatimVerifiedBadge />
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </Table>
      </div>
    </div>
  );
}
