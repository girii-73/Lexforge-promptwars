import type {
  AgentTraceEvent,
  AnalysisReport,
  AnalysisRequest,
  ConfigResponse,
} from "@/types/lexforge";

const API_BASE_URL = (process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000").replace(
  /\/$/,
  ""
);

export async function fetchConfig(signal?: AbortSignal): Promise<ConfigResponse> {
  const response = await fetch(`${API_BASE_URL}/api/config`, {
    method: "GET",
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    throw new Error(`Failed to load configuration (HTTP ${response.status}).`);
  }
  return (await response.json()) as ConfigResponse;
}

export async function streamAnalysis(
  payload: AnalysisRequest,
  onTrace: (event: AgentTraceEvent) => void,
  signal?: AbortSignal
): Promise<AnalysisReport> {
  const response = await fetch(`${API_BASE_URL}/api/analyze/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
    },
    body: JSON.stringify(payload),
    signal,
  });

  if (!response.ok) {
    let message = `Analysis failed (HTTP ${response.status}).`;
    try {
      const errData = (await response.json()) as { detail?: unknown };
      if (typeof errData.detail === "string") {
        message = errData.detail;
      }
    } catch {
      // keep default HTTP status message
    }
    throw new Error(message);
  }

  if (!response.body) {
    throw new Error("Streaming response body is unavailable.");
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";
  let finalReport: AnalysisReport | null = null;

  const processBlock = (block: string) => {
    const lines = block.split(/\r?\n/);
    let eventType = "message";
    const dataLines: string[] = [];

    for (const line of lines) {
      if (line.startsWith("event:")) {
        eventType = line.slice("event:".length).trim();
      } else if (line.startsWith("data:")) {
        dataLines.push(line.slice("data:".length).trim());
      }
    }

    if (dataLines.length === 0) return;
    const rawJson = dataLines.join("\n");
    const parsed = JSON.parse(rawJson) as unknown;

    if (eventType === "trace") {
      onTrace(parsed as AgentTraceEvent);
    } else if (eventType === "report") {
      finalReport = parsed as AnalysisReport;
    } else if (eventType === "error") {
      const errObj = parsed as { detail?: string };
      throw new Error(errObj.detail ?? "Analysis failed during streaming.");
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary = buffer.indexOf("\n\n");
    while (boundary !== -1) {
      const chunk = buffer.slice(0, boundary).trim();
      buffer = buffer.slice(boundary + 2);
      if (chunk.length > 0) {
        processBlock(chunk);
      }
      boundary = buffer.indexOf("\n\n");
    }
  }

  if (buffer.trim().length > 0) {
    processBlock(buffer.trim());
  }

  if (!finalReport) {
    throw new Error("Stream ended before a final report was received.");
  }
  return finalReport;
}

export function triggerFileDownload(filename: string, content: string, mimeType: string): void {
  const blob = new Blob([content], { type: mimeType });
  const url = URL.createObjectURL(blob);
  const anchor = document.createElement("a");
  anchor.href = url;
  anchor.download = filename;
  document.body.appendChild(anchor);
  anchor.click();
  document.body.removeChild(anchor);
  URL.revokeObjectURL(url);
}
