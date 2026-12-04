"use client";

import React, { useState } from "react";
import type {
  AnalysisRequest,
  JurisdictionConfig,
  PresetScenario,
  Sector,
  SectorOption,
} from "@/types/lexforge";

interface FeatureFormProps {
  jurisdictions: JurisdictionConfig[];
  sectors: SectorOption[];
  presets: PresetScenario[];
  maxFeatureChars: number;
  isAnalyzing: boolean;
  hasAmendmentPreset: boolean;
  onSubmit: (request: AnalysisRequest, withMidRunAmendment: boolean) => void;
}

export function FeatureForm({
  jurisdictions,
  sectors,
  presets,
  maxFeatureChars,
  isAnalyzing,
  hasAmendmentPreset,
  onSubmit,
}: FeatureFormProps) {
  const defaultPreset = presets[0];
  const [featureDescription, setFeatureDescription] = useState<string>(
    defaultPreset?.feature_description ?? ""
  );
  const [selectedJurisdictions, setSelectedJurisdictions] = useState<string[]>(
    defaultPreset?.jurisdictions ?? jurisdictions.map((j) => j.code)
  );
  const [sector, setSector] = useState<Sector>(defaultPreset?.sector ?? "fintech");
  const [validationError, setValidationError] = useState<string | null>(null);

  const applyPreset = (preset: PresetScenario) => {
    setFeatureDescription(preset.feature_description);
    setSelectedJurisdictions(preset.jurisdictions);
    setSector(preset.sector);
    setValidationError(null);
  };

  const toggleJurisdiction = (code: string) => {
    setValidationError(null);
    setSelectedJurisdictions((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code]
    );
  };

  const validateAndRun = (withMidRunAmendment: boolean) => {
    const cleaned = featureDescription.trim();
    if (cleaned.length < 10) {
      setValidationError("Describe the proposed product feature using at least 10 characters.");
      return;
    }
    if (cleaned.length > maxFeatureChars) {
      setValidationError(
        `Feature description exceeds the ${maxFeatureChars}-character safety limit.`
      );
      return;
    }
    if (selectedJurisdictions.length === 0) {
      setValidationError("Select at least one corpus jurisdiction to analyze.");
      return;
    }
    setValidationError(null);
    onSubmit(
      {
        feature_description: cleaned,
        jurisdictions: selectedJurisdictions,
        sector,
      },
      withMidRunAmendment
    );
  };

  const handleSubmit = (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    validateAndRun(false);
  };

  return (
    <section className="card" aria-labelledby="input-heading">
      <div className="section-header">
        <div>
          <h2 id="input-heading">Proposed Product Feature &amp; Corpus Scope</h2>
          <p className="muted">
            Jurisdictions and demo presets below are derived dynamically from the active corpus.
          </p>
        </div>
      </div>

      {presets.length > 0 && (
        <div className="preset-bar" aria-label="Corpus-derived demo presets">
          <span className="preset-label">Corpus-derived demo presets:</span>
          <div className="preset-buttons">
            {presets.map((preset) => (
              <button
                key={preset.id}
                type="button"
                className="btn-preset"
                onClick={() => applyPreset(preset)}
                disabled={isAnalyzing}
              >
                {preset.title}
              </button>
            ))}
          </div>
        </div>
      )}

      <form onSubmit={handleSubmit} noValidate className="feature-form">
        <div className="form-field">
          <div className="label-row">
            <label htmlFor="feature-description">Proposed feature description</label>
            <span className="char-count" id="feature-char-count">
              {featureDescription.length} / {maxFeatureChars} chars
            </span>
          </div>
          <textarea
            id="feature-description"
            name="feature_description"
            rows={4}
            maxLength={maxFeatureChars}
            value={featureDescription}
            onChange={(e) => {
              setFeatureDescription(e.target.value);
              setValidationError(null);
            }}
            placeholder="Describe data flows, retention windows, cross-border transfers, user age, and AI/audit handling..."
            aria-describedby="feature-char-count feature-help"
            required
          />
          <p id="feature-help" className="field-hint">
            Treated as untrusted input with prompt-injection delimiting; never logged by default.
          </p>
        </div>

        <div className="form-grid">
          <fieldset className="form-fieldset">
            <legend>Active corpus jurisdictions</legend>
            <div className="checkbox-grid">
              {jurisdictions.map((jur) => {
                const checked = selectedJurisdictions.includes(jur.code);
                const checkboxId = `jur-${jur.code.toLowerCase()}`;
                return (
                  <label key={jur.code} htmlFor={checkboxId} className="checkbox-card">
                    <input
                      id={checkboxId}
                      type="checkbox"
                      checked={checked}
                      onChange={() => toggleJurisdiction(jur.code)}
                      disabled={isAnalyzing}
                    />
                    <span>
                      <strong>
                        {jur.code} — {jur.name}
                      </strong>
                      <small>{jur.section_count} section(s) in corpus</small>
                    </span>
                  </label>
                );
              })}
            </div>
          </fieldset>

          <div className="form-field">
            <label htmlFor="sector-select">Industry sector overlay</label>
            <select
              id="sector-select"
              name="sector"
              value={sector}
              onChange={(e) => setSector(e.target.value as Sector)}
              disabled={isAnalyzing}
            >
              {sectors.map((item) => (
                <option key={item.value} value={item.value}>
                  {item.label}
                </option>
              ))}
            </select>
            <p className="field-hint">
              Applies taxonomy tag overlays across the loaded corpus sections.
            </p>
          </div>
        </div>

        {validationError && (
          <div role="alert" className="alert-error">
            {validationError}
          </div>
        )}

        <div className="form-actions">
          <button type="submit" className="btn-primary" disabled={isAnalyzing}>
            {isAnalyzing ? "Running multi-agent analysis..." : "Analyze Regulatory Conflicts"}
          </button>
          {hasAmendmentPreset && (
            <button
              type="button"
              className="btn-secondary"
              onClick={() => validateAndRun(true)}
              disabled={isAnalyzing}
            >
              Run &amp; Inject Demo Amendment Mid-Run
            </button>
          )}
          <button
            type="button"
            className="btn-secondary"
            onClick={() => {
              setFeatureDescription("");
              setValidationError(null);
            }}
            disabled={isAnalyzing}
          >
            Clear description
          </button>
        </div>
      </form>
    </section>
  );
}
