"use client";

import React from "react";
import type { FeatureProfile } from "@/types/lexforge";

interface FeatureProfileCardProps {
  profile: FeatureProfile;
}

export const FeatureProfileCard = React.memo(function FeatureProfileCard({
  profile,
}: FeatureProfileCardProps) {
  return (
    <section className="card" aria-labelledby="profile-heading">
      <div className="section-header">
        <div>
          <h2 id="profile-heading">Structured Feature Profile</h2>
          <p className="muted">
            Normalized technical footprint extracted by the Feature Profiler agent.
          </p>
        </div>
        <span className="pill">
          Extraction confidence: {Math.round(profile.extraction_confidence * 100)}%
        </span>
      </div>

      <dl className="profile-grid">
        <div className="profile-item">
          <dt>Data Categories</dt>
          <dd>{profile.data_categories.join(", ") || "None"}</dd>
        </div>
        <div className="profile-item">
          <dt>Purposes</dt>
          <dd>{profile.purposes.join(", ") || "None"}</dd>
        </div>
        <div className="profile-item">
          <dt>User Groups &amp; Minimum Age</dt>
          <dd>
            {profile.user_groups.join(", ")} (Minimum age:{" "}
            {profile.minimum_user_age !== null ? `${profile.minimum_user_age}+` : "Not specified"})
          </dd>
        </div>
        <div className="profile-item">
          <dt>Cross-Border Transfers</dt>
          <dd>
            {profile.cross_border_transfers
              ? `Yes -> ${profile.transfer_destinations.join(", ")}`
              : "None detected"}
          </dd>
        </div>
        <div className="profile-item">
          <dt>AI &amp; Automated Inference</dt>
          <dd>
            {profile.ai_use
              ? profile.ai_capabilities.join(", ") || "General AI enabled"
              : "No AI usage"}
          </dd>
        </div>
        <div className="profile-item">
          <dt>Retention Window</dt>
          <dd>{profile.retention_label}</dd>
        </div>
        <div className="profile-item profile-item-wide">
          <dt>Data Flows</dt>
          <dd>{profile.data_flows.join(" | ")}</dd>
        </div>
      </dl>
    </section>
  );
});
