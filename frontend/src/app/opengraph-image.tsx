import { ImageResponse } from "next/og";

export const alt = "LexForge — Cross-Jurisdictional Regulatory Conflict Resolver";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

export default function OpenGraphImage() {
  return new ImageResponse(
    <div
      style={{
        width: "100%",
        height: "100%",
        display: "flex",
        flexDirection: "column",
        justifyContent: "space-between",
        backgroundColor: "#F7F5EE",
        padding: "56px",
        border: "12px solid #0A0A0A",
        color: "#0A0A0A",
        fontFamily: "sans-serif",
      }}
    >
      <div style={{ display: "flex", alignItems: "center", gap: "18px" }}>
        <div
          style={{
            width: "72px",
            height: "72px",
            backgroundColor: "#D7FF3D",
            border: "6px solid #0A0A0A",
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            fontSize: "34px",
            fontWeight: 700,
          }}
        >
          LF
        </div>
        <div style={{ fontSize: "42px", fontWeight: 700 }}>LexForge</div>
      </div>
      <div style={{ fontSize: "68px", fontWeight: 700, lineHeight: 1.05, maxWidth: "900px" }}>
        Prove regulatory conflicts before you ship.
      </div>
      <div
        style={{
          display: "flex",
          gap: "16px",
          fontSize: "24px",
          fontWeight: 700,
        }}
      >
        <div
          style={{
            backgroundColor: "#66E8FA",
            border: "4px solid #0A0A0A",
            padding: "10px 20px",
          }}
        >
          Verbatim Citations
        </div>
        <div
          style={{
            backgroundColor: "#FF94B8",
            border: "4px solid #0A0A0A",
            padding: "10px 20px",
          }}
        >
          Formal Proofs
        </div>
        <div
          style={{
            backgroundColor: "#FFE156",
            border: "4px solid #0A0A0A",
            padding: "10px 20px",
          }}
        >
          Simulated Amendments
        </div>
      </div>
    </div>,
    { ...size }
  );
}
