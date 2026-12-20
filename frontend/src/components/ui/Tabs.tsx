"use client";

import React, { useRef } from "react";

export interface TabItem<T extends string> {
  id: T;
  label: string;
  count?: number;
}

export interface TabsProps<T extends string> {
  items: ReadonlyArray<TabItem<T>>;
  activeId: T;
  onChange: (id: T) => void;
  ariaLabel: string;
  panelIdPrefix?: string;
}

export function Tabs<T extends string>({
  items,
  activeId,
  onChange,
  ariaLabel,
  panelIdPrefix = "panel",
}: TabsProps<T>) {
  const btnRefs = useRef<Array<HTMLButtonElement | null>>([]);

  const handleKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>, index: number) => {
    let nextIdx = -1;
    if (event.key === "ArrowRight") nextIdx = (index + 1) % items.length;
    else if (event.key === "ArrowLeft") nextIdx = (index - 1 + items.length) % items.length;
    else if (event.key === "Home") nextIdx = 0;
    else if (event.key === "End") nextIdx = items.length - 1;
    if (nextIdx === -1) return;
    event.preventDefault();
    const nextItem = items[nextIdx];
    if (nextItem) {
      onChange(nextItem.id);
      btnRefs.current[nextIdx]?.focus();
    }
  };

  return (
    <div role="tablist" aria-label={ariaLabel} className="nb-tabs-list">
      {items.map((item, idx) => {
        const selected = item.id === activeId;
        return (
          <button
            key={item.id}
            ref={(el) => {
              btnRefs.current[idx] = el;
            }}
            type="button"
            role="tab"
            id={`tab-${item.id}`}
            aria-selected={selected}
            aria-controls={`${panelIdPrefix}-${item.id}`}
            tabIndex={selected ? 0 : -1}
            className="nb-tab"
            onClick={() => onChange(item.id)}
            onKeyDown={(e) => handleKeyDown(e, idx)}
          >
            <span>{item.label}</span>
            {typeof item.count === "number" && <span className="nb-tab-count">{item.count}</span>}
          </button>
        );
      })}
    </div>
  );
}
