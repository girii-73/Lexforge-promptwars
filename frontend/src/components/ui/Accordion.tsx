"use client";

import React, { useId, useState } from "react";
import { ChevronDownIcon, ChevronUpIcon } from "@/components/ui/Icons";

export interface AccordionProps {
  title: string;
  subtitle?: string;
  defaultOpen?: boolean;
  children: React.ReactNode;
}

export function Accordion({ title, subtitle, defaultOpen = false, children }: AccordionProps) {
  const [open, setOpen] = useState(defaultOpen);
  const bodyId = useId();

  return (
    <div className="nb-accordion">
      <button
        type="button"
        className="nb-accordion-trigger"
        aria-expanded={open}
        aria-controls={bodyId}
        onClick={() => setOpen((prev) => !prev)}
      >
        <span>
          <span>{title}</span>
          {subtitle && (
            <span className="muted mono" style={{ display: "block", fontWeight: 400 }}>
              {subtitle}
            </span>
          )}
        </span>
        {open ? <ChevronUpIcon size={16} /> : <ChevronDownIcon size={16} />}
      </button>
      {open && (
        <div id={bodyId} className="nb-accordion-body">
          {children}
        </div>
      )}
    </div>
  );
}
