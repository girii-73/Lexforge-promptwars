import React from "react";
import { CheckIcon } from "@/components/ui/Icons";

export interface StepItem {
  id: number;
  label: string;
}

export interface StepperProps {
  steps: ReadonlyArray<StepItem>;
  currentStep: number;
  ariaLabel?: string;
}

export function Stepper({ steps, currentStep, ariaLabel = "Wizard progress" }: StepperProps) {
  return (
    <nav aria-label={ariaLabel}>
      <ol className="nb-stepper">
        {steps.map((step) => {
          const done = step.id < currentStep;
          const active = step.id === currentStep;
          const cls = ["nb-step", active ? "nb-step-active" : "", done ? "nb-step-done" : ""]
            .filter(Boolean)
            .join(" ");
          return (
            <li key={step.id} className={cls} aria-current={active ? "step" : undefined}>
              <span className="nb-step-num" aria-hidden="true">
                {done ? <CheckIcon size={14} /> : step.id}
              </span>
              <span>
                {step.label}
                {done && <span className="sr-only"> (completed)</span>}
              </span>
            </li>
          );
        })}
      </ol>
    </nav>
  );
}
