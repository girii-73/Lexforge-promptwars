import React from "react";
import { Card, SkeletonGroup } from "@/components/ui";

export default function LoadingPage() {
  return (
    <div className="page-shell">
      <main id="main-content" className="main-wrap" tabIndex={-1}>
        <Card tone="surface">
          <SkeletonGroup lines={5} label="Loading LexForge" />
        </Card>
      </main>
    </div>
  );
}
