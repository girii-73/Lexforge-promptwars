import React from "react";

export interface TableProps {
  ariaLabel: string;
  caption: string;
  className?: string;
  children: React.ReactNode;
}

export function Table({ ariaLabel, caption, className = "", children }: TableProps) {
  return (
    <div
      className={`table-scroll ${className}`.trim()}
      role="region"
      aria-label={ariaLabel}
      tabIndex={0}
    >
      <table className="data-table">
        <caption>{caption}</caption>
        {children}
      </table>
    </div>
  );
}
