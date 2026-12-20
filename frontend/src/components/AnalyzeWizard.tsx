"use client";

import React, { useState } from "react";
import { Badge, Button, Card, Chip, Stepper } from "@/components/ui";
import { AlertCircleIcon, ArrowLeftIcon, ArrowRightIcon, ZapIcon } from "@/components/ui/Icons";
import { MIN_FEATURE_DESCRIPTION_CHARS, WIZARD_STEPS } from "@/lib/constants";
import type {
  AnalysisRequest,
  JurisdictionConfig,
  PresetScenario,
  Sector,
  SectorOption,
} from "@/types/lexforge";

interface AnalyzeWizardProps {
  jurisdictions: JurisdictionConfig[];
  sectors: SectorOption[];
  presets: PresetScenario[];
  maxFeatureChars: number;
  isAnalyzing: boolean;
  hasAmendmentPreset: boolean;
  onSubmit: (request: AnalysisRequest, withMidRunAmendment: boolean) => void;
}

export function AnalyzeWizard({
  jurisdictions,
  sectors,
  presets,
  maxFeatureChars,
  isAnalyzing,
  hasAmendmentPreset,
  onSubmit,
}: AnalyzeWizardProps) {
  const defaultPreset = presets[0];
  const [step, setStep] = useState<number>(1);
  const [featureDescription, setFeatureDescription] = useState<string>(
    defaultPreset?.feature_description ?? ""
  );
  const [selectedJurisdictions, setSelectedJurisdictions] = useState<string[]>(
    defaultPreset?.jurisdictions ?? jurisdictions.map((j) => j.code)
  );
  const [sector, setSector] = useState<Sector>(defaultPreset?.sector ?? "fintech");
  const [activePresetId, setActivePresetId] = useState<string | null>(defaultPreset?.id ?? null);
  const [validationError, setValidationError] = useState<string | null>(null);

  const applyPreset = (preset: PresetScenario) => {
    setFeatureDescription(preset.feature_description);
    setSelectedJurisdictions(preset.jurisdictions);
    setSector(preset.sector);
    setActivePresetId(preset.id);
    setValidationError(null);
  };

  const toggleJurisdiction = (code: string) => {
    setValidationError(null);
    setActivePresetId(null);
    setSelectedJurisdictions((prev) =>
      prev.includes(code) ? prev.filter((item) => item !== code) : [...prev, code]
    );
  };

  const goToStep2 = () => {
    const cleaned = featureDescription.trim();
    if (cleaned.length < MIN_FEATURE_DESCRIPTION_CHARS) {
      setValidationError(
        `Describe the product feature using at least ${MIN_FEATURE_DESCRIPTION_CHARS} characters.`
      );
      return;
    }
    if (cleaned.length > maxFeatureChars) {
      setValidationError(`Feature description exceeds the ${maxFeatureChars}-character limit.`);
      return;
    }
    setValidationError(null);
    setStep(2);
  };

  const goToStep3 = () => {
    if (selectedJurisdictions.length === 0) {
      setValidationError("Select at least one jurisdiction before continuing.");
      return;
    }
    setValidationError(null);
    setStep(3);
  };

  const runAnalysis = (withMidRunAmendment: boolean) => {
    setValidationError(null);
    onSubmit(
      {
        feature_description: featureDescription.trim(),
        jurisdictions: selectedJurisdictions,
        sector,
      },
      withMidRunAmendment
    );
  };

  const activeSectorLabel = sectors.find((s) => s.value === sector)?.label ?? sector;

  return (
    <div className="stack">
      <Stepper steps={WIZARD_STEPS} currentStep={step} ariaLabel="Analysis wizard steps" />

      {step === 1 && (
        <Card tone="surface" ariaLabelledBy="step1-heading" className="nb-rise">
          <div className="stack">
            <div className="section-heading-row" style={{ marginBottom: 0 }}>
              <div>
                <Badge tone="cyan">STEP 1 OF 3</Badge>
                <h1 id="step1-heading" style={{ marginTop: "0.4rem" }}>
                  Describe the product feature
                </h1>
              </div>
              <span className="mono muted">
                {featureDescription.length} / {maxFeatureChars}
              </span>
            </div>

            <div className="form-field">
              <label htmlFor="feature-description">Proposed feature description</label>
              <textarea
                id="feature-description"
                rows={4}
                maxLength={maxFeatureChars}
                value={featureDescription}
                onChange={(e) => {
                  setFeatureDescription(e.target.value);
                  setActivePresetId(null);
                  setValidationError(null);
                }}
                placeholder="Describe data flows, retention windows, transfers, age thresholds, and AI use…"
                aria-describedby="feature-privacy-hint"
              />
              <p id="feature-privacy-hint" className="muted">
                Treated as untrusted data. Never logged by default.
              </p>
            </div>

            {presets.length > 0 && (
              <div className="stack-sm">
                <h2 className="kicker">Or load a corpus-derived preset</h2>
                <div className="grid-2">
                  {presets.map((preset) => {
                    const selected = activePresetId === preset.id;
                    return (
                      <button
                        key={preset.id}
                        type="button"
                        aria-pressed={selected}
                        className={`preset-card ${selected ? "preset-card-selected" : ""}`.trim()}
                        onClick={() => applyPreset(preset)}
                      >
                        <div className="item-card-head">
                          <strong>{preset.title}</strong>
                          {selected && <Badge>Selected</Badge>}
                        </div>
                        <p className="muted clamp-1">{preset.description}</p>
                        <div className="row-wrap">
                          <Chip>{preset.sector}</Chip>
                          <Chip>{preset.jurisdictions.join(" · ")}</Chip>
                        </div>
                      </button>
                    );
                  })}
                </div>
              </div>
            )}

            {validationError && (
              <div role="alert" className="nb-error">
                <div className="nb-error-head">
                  <AlertCircleIcon size={18} />
                  <strong>{validationError}</strong>
                </div>
              </div>
            )}

            <div className="wizard-actions">
              <Button
                variant="ghost"
                onClick={() => {
                  setFeatureDescription("");
                  setActivePresetId(null);
                  setValidationError(null);
                }}
              >
                Clear description
              </Button>
              <Button variant="primary" onClick={goToStep2}>
                <span>Next: Jurisdictions &amp; sector</span>
                <span className="nb-cta-arrow" aria-hidden="true">
                  <ArrowRightIcon size={15} />
                </span>
              </Button>
            </div>
          </div>
        </Card>
      )}

      {step === 2 && (
        <Card tone="surface" ariaLabelledBy="step2-heading" className="nb-rise">
          <div className="stack">
            <div>
              <Badge tone="pink">STEP 2 OF 3</Badge>
              <h1 id="step2-heading" style={{ marginTop: "0.4rem" }}>
                Pick jurisdictions &amp; sector
              </h1>
            </div>

            <fieldset className="form-fieldset">
              <legend>Target jurisdictions (from active corpus)</legend>
              <div className="chip-wrap">
                {jurisdictions.map((jur) => (
                  <Chip
                    key={jur.code}
                    selected={selectedJurisdictions.includes(jur.code)}
                    meta={`${jur.section_count} sec`}
                    onClick={() => toggleJurisdiction(jur.code)}
                  >
                    {jur.code} · {jur.name}
                  </Chip>
                ))}
              </div>
            </fieldset>

            <fieldset className="form-fieldset">
              <legend>Industry sector overlay</legend>
              <div className="chip-wrap" role="group" aria-label="Sector selection">
                {sectors.map((item) => (
                  <Chip
                    key={item.value}
                    selected={sector === item.value}
                    onClick={() => {
                      setSector(item.value);
                      setActivePresetId(null);
                    }}
                  >
                    {item.label}
                  </Chip>
                ))}
              </div>
            </fieldset>

            {validationError && (
              <div role="alert" className="nb-error">
                <div className="nb-error-head">
                  <AlertCircleIcon size={18} />
                  <strong>{validationError}</strong>
                </div>
              </div>
            )}

            <div className="wizard-actions">
              <Button variant="secondary" onClick={() => setStep(1)}>
                <ArrowLeftIcon size={15} />
                <span>Back</span>
              </Button>
              <Button variant="primary" onClick={goToStep3}>
                <span>Next: Review &amp; run</span>
                <span className="nb-cta-arrow" aria-hidden="true">
                  <ArrowRightIcon size={15} />
                </span>
              </Button>
            </div>
          </div>
        </Card>
      )}

      {step === 3 && (
        <Card tone="surface" ariaLabelledBy="step3-heading" className="nb-rise">
          <div className="stack">
            <div>
              <Badge tone="warning">STEP 3 OF 3</Badge>
              <h1 id="step3-heading" style={{ marginTop: "0.4rem" }}>
                Review &amp; run analysis
              </h1>
            </div>

            <Card tone="paper" flat>
              <div className="stack-sm">
                <h2 className="kicker">Feature summary</h2>
                <p className="secondary reading-copy clamp-3">{featureDescription}</p>
                <div className="row-wrap">
                  <Badge tone="cyan">{activeSectorLabel}</Badge>
                  {selectedJurisdictions.map((code) => (
                    <Chip key={code}>{code}</Chip>
                  ))}
                </div>
              </div>
            </Card>

            <div className="wizard-actions">
              <Button variant="secondary" onClick={() => setStep(2)} disabled={isAnalyzing}>
                <ArrowLeftIcon size={15} />
                <span>Back</span>
              </Button>
              <div className="row-wrap">
                {hasAmendmentPreset && (
                  <Button variant="accent" disabled={isAnalyzing} onClick={() => runAnalysis(true)}>
                    Run &amp; Inject Demo Amendment Mid-Run
                  </Button>
                )}
                <Button variant="primary" disabled={isAnalyzing} onClick={() => runAnalysis(false)}>
                  <ZapIcon size={15} />
                  <span>{isAnalyzing ? "Running analysis…" : "Analyze Regulatory Conflicts"}</span>
                </Button>
              </div>
            </div>
          </div>
        </Card>
      )}
    </div>
  );
}
