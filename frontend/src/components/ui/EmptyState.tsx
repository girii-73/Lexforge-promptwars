import React from "react";

export interface EmptyStateProps {
  icon?: React.ReactNode;
  title: string;
  description: string;
  action?: React.ReactNode;
}

export function EmptyState({ icon, title, description, action }: EmptyStateProps) {
  return (
    <div className="nb-empty" role="status">
      {icon}
      <h3>{title}</h3>
      <p className="muted reading-copy">{description}</p>
      {action}
    </div>
  );
}
