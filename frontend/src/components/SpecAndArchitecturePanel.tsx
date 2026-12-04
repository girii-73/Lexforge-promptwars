"use client";

import React, { useState } from "react";
import { VerbatimVerifiedBadge } from "@/components/StatusBadge";
import type { SpecVersionBundle } from "@/types/lexforge";

interface SpecAndArchitecturePanelProps {
  specVersions: SpecVersionBundle[];
}

export function SpecAndArchitecturePanel({ specVersions }: SpecAndArchitecturePanelProps) {
  const latestVersion = specVersions[specVersions.length - 1]?.version ?? 1;
  const [selectedOverride, setSelectedOverride] = useState<{
    latestAtSelection: number;
    ver: number;
  } | null>(null);

  const selectedVer =
    selectedOverride && selectedOverride.latestAtSelection === latestVersion
      ? selectedOverride.ver
      : latestVersion;

  const activeBundle =
    specVersions.find((v) => v.version === selectedVer) ?? specVersions[specVersions.length - 1];

  const [showMermaid, setShowMermaid] = useState(true);

  if (!activeBundle) return null;

  const arch = activeBundle.architecture_spec;

  return (
    <section className="card" aria-labelledby="specs-heading">
      <div className="section-header">
        <div>
          <h2 id="specs-heading">
            Compliant Architecture &amp; Policy Specification (v{activeBundle.version})
          </h2>
          <p className="muted">
            Versioned technical blueprint (residency zones, components, flows, Mermaid) and numbered
            REQ-001+ policy requirements.
          </p>
        </div>

        <div className="spec-version-tabs" role="group" aria-label="Specification versions">
          {specVersions.map((bundle) => (
            <button
              key={bundle.version}
              type="button"
              className={bundle.version === activeBundle.version ? "btn-primary" : "btn-secondary"}
              aria-pressed={bundle.version === activeBundle.version}
              onClick={() =>
                setSelectedOverride({ latestAtSelection: latestVersion, ver: bundle.version })
              }
            >
              {bundle.label}
            </button>
          ))}
        </div>
      </div>

      <div className="summary-two-col" style={{ marginBottom: "1rem" }}>
        <div className="profile-item">
          <dl>
            <dt>Residency Zones (v{arch.version})</dt>
            <dd>{arch.residency_zones.join(", ")}</dd>
          </dl>
          <h3 style={{ marginTop: "0.75rem" }}>Components ({arch.components.length})</h3>
          <ul>
            {arch.components.map((comp) => (
              <li key={comp.id}>
                <strong>{comp.name}</strong> [{comp.zone}]: {comp.purpose}
              </li>
            ))}
          </ul>
        </div>

        <div className="profile-item">
          <div className="label-row">
            <strong>Architecture Blueprint ({showMermaid ? "Mermaid" : "JSON"})</strong>
            <button
              type="button"
              className="btn-preset"
              onClick={() => setShowMermaid((prev) => !prev)}
            >
              {showMermaid ? "View Spec JSON" : "View Mermaid"}
            </button>
          </div>
          <div
            className="markdown-preview"
            role="region"
            aria-label="Architecture specification code"
            tabIndex={0}
            style={{ maxHeight: "16rem", marginTop: "0.5rem" }}
          >
            <pre>{showMermaid ? arch.mermaid_diagram : JSON.stringify(arch, null, 2)}</pre>
          </div>
        </div>
      </div>

      <h3>
        Numbered Policy Specification ({activeBundle.policy_requirements.length} requirements)
      </h3>
      <div
        className="table-scroll"
        role="region"
        aria-label="Policy requirements table"
        tabIndex={0}
      >
        <table className="data-table">
          <caption>
            Numbered policy requirements (REQ-001...) with verbatim corpus citations.
          </caption>
          <thead>
            <tr>
              <th scope="col">ID</th>
              <th scope="col">Requirement &amp; Time Bound</th>
              <th scope="col">Linked Conflicts</th>
              <th scope="col">Corpus Citations</th>
            </tr>
          </thead>
          <tbody>
            {activeBundle.policy_requirements.map((req) => (
              <tr key={req.req_id}>
                <th scope="row">
                  <span className="jur-code">{req.req_id}</span>
                  <span className="pill">v{req.version_created}</span>
                </th>
                <td>
                  <div className="provision-title">{req.title}</div>
                  <p className="cell-text">{req.requirement_text}</p>
                  {req.strictest_time_bound_hours !== null && (
                    <span className="badge badge-critical">
                      Strict Limit: &lt;= {req.strictest_time_bound_hours} hours
                    </span>
                  )}
                </td>
                <td>{req.linked_conflict_ids.join(", ") || "Mandatory baseline"}</td>
                <td>
                  <VerbatimVerifiedBadge />
                  <ul className="citation-list" style={{ marginTop: "0.4rem" }}>
                    {req.citations.map((cite) => (
                      <li key={`${req.req_id}-${cite.section_id}`} style={{ fontSize: "0.82rem" }}>
                        <strong>{cite.section_id}:</strong> &ldquo;
                        {cite.verbatim_quote.slice(0, 130)}...&rdquo;
                      </li>
                    ))}
                  </ul>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
