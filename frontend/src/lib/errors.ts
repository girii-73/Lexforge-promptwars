export interface FriendlyError {
  title: string;
  message: string;
  action: string;
  technicalDetails: string;
}

export function toFriendlyError(
  error: unknown,
  context: "health" | "config" | "upload" | "analysis" | "amendment" | "reset" = "config"
): FriendlyError {
  const raw =
    error instanceof Error
      ? `${error.name}: ${error.message}`
      : typeof error === "string"
        ? error
        : "Unknown runtime error";
  const lower = raw.toLowerCase();

  if (
    lower.includes("failed to fetch") ||
    lower.includes("networkerror") ||
    lower.includes("load failed") ||
    lower.includes("connection refused") ||
    lower.includes("fetch failed")
  ) {
    return {
      title: "Unable to reach the analysis engine",
      message:
        "The backend service did not respond. On free-tier hosting it may still be waking up, or the local API server may not be running.",
      action:
        "Wait a few seconds and click Retry. If running locally, confirm the backend is started and matches NEXT_PUBLIC_API_URL.",
      technicalDetails: raw,
    };
  }

  if (lower.includes("abort") || lower.includes("timeout") || lower.includes("timed out")) {
    return {
      title: "The engine took too long to respond",
      message:
        "The request exceeded the timeout window. Cold starts can take up to 30 seconds before the first response arrives.",
      action: "Click Retry to reconnect automatically.",
      technicalDetails: raw,
    };
  }

  if (lower.includes("http 429") || lower.includes("rate limit")) {
    return {
      title: "Too many requests in a short window",
      message: "The API rate limit protected the engine from overload.",
      action: "Wait a moment before clicking Retry.",
      technicalDetails: raw,
    };
  }

  if (lower.includes("http 413")) {
    return {
      title: "Uploaded corpus file is too large",
      message: "One or more files exceeded the 5 MiB per-file safety limit.",
      action: "Split the corpus into smaller files or remove scanned image PDFs and try again.",
      technicalDetails: raw,
    };
  }

  if (lower.includes("http 422") || lower.includes("emptycorpus") || lower.includes("synthetic")) {
    return {
      title: "Input could not be validated",
      message:
        context === "upload"
          ? "The uploaded file did not contain valid, non-synthetic regulatory sections."
          : "The request parameters did not pass schema validation against the active corpus.",
      action:
        context === "upload"
          ? "Upload a UTF-8 .json, .md, .txt, .html, or text-based .pdf document with readable sections."
          : "Review your feature description, selected jurisdictions, or amendment payload and retry.",
      technicalDetails: raw,
    };
  }

  if (lower.includes("http 5")) {
    return {
      title: "The analysis engine hit an internal error",
      message: "The backend returned a server error while processing your request.",
      action: "Retry in a few seconds. Expand Details below if the problem persists.",
      technicalDetails: raw,
    };
  }

  if (context === "analysis") {
    return {
      title: "Analysis could not complete",
      message: "The multi-agent stream ended before a final verified report was delivered.",
      action: "Click Retry to rerun the analysis. No partial unverified claims were displayed.",
      technicalDetails: raw,
    };
  }

  if (context === "amendment") {
    return {
      title: "Simulated amendment could not be applied",
      message:
        "Check that the target section ID matches an active corpus section and the amendment JSON is valid.",
      action: "Fix the target section ID or text, then try applying the amendment again.",
      technicalDetails: raw,
    };
  }

  return {
    title: "Something went wrong",
    message: "The action did not complete as expected.",
    action: "Click Retry. Expand Details below for diagnostic output.",
    technicalDetails: raw,
  };
}
