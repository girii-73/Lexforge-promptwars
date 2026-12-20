"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { pingHealth } from "@/lib/api";
import {
  HEALTH_MAX_WAIT_SECONDS,
  HEALTH_POLL_TIMEOUT_MS,
  HEALTH_RETRY_DELAYS_MS,
} from "@/lib/constants";
import { toFriendlyError, type FriendlyError } from "@/lib/errors";

export type EngineStatus = "online" | "waking" | "offline";

export interface EngineHealthState {
  status: EngineStatus;
  attempt: number;
  elapsedSeconds: number;
  error: FriendlyError | null;
  retry: () => void;
}

export function useEngineHealth(skipInitialPing: boolean): EngineHealthState {
  const [status, setStatus] = useState<EngineStatus>(skipInitialPing ? "online" : "waking");
  const [attempt, setAttempt] = useState(0);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);
  const [error, setError] = useState<FriendlyError | null>(null);
  const [retryNonce, setRetryNonce] = useState(0);
  const startTimeRef = useRef<number>(0);

  const retry = useCallback(() => {
    setStatus("waking");
    setError(null);
    setAttempt(0);
    setElapsedSeconds(0);
    setRetryNonce((n) => n + 1);
  }, []);

  useEffect(() => {
    if (skipInitialPing) return;
    let cancelled = false;
    let timerId: number | null = null;
    let activeController: AbortController | null = null;
    startTimeRef.current = Date.now();

    const elapsedInterval = window.setInterval(() => {
      if (!cancelled) {
        setElapsedSeconds(Math.floor((Date.now() - startTimeRef.current) / 1000));
      }
    }, 1000);

    const runAttempt = async (tryIndex: number) => {
      if (cancelled) return;
      setAttempt(tryIndex + 1);
      setStatus("waking");

      const controller = new AbortController();
      activeController = controller;
      const timeoutId = window.setTimeout(() => controller.abort(), HEALTH_POLL_TIMEOUT_MS);

      try {
        await pingHealth(controller.signal);
        window.clearTimeout(timeoutId);
        if (cancelled) return;
        setStatus("online");
        setError(null);
        window.clearInterval(elapsedInterval);
      } catch (err: unknown) {
        window.clearTimeout(timeoutId);
        if (cancelled) return;

        const elapsed = Math.floor((Date.now() - startTimeRef.current) / 1000);
        if (tryIndex < HEALTH_RETRY_DELAYS_MS.length && elapsed < HEALTH_MAX_WAIT_SECONDS) {
          const delay = HEALTH_RETRY_DELAYS_MS[tryIndex] ?? 5_000;
          timerId = window.setTimeout(() => {
            void runAttempt(tryIndex + 1);
          }, delay);
        } else {
          setStatus("offline");
          setError(toFriendlyError(err, "health"));
          window.clearInterval(elapsedInterval);
        }
      }
    };

    void runAttempt(0);

    return () => {
      cancelled = true;
      activeController?.abort();
      if (timerId !== null) window.clearTimeout(timerId);
      window.clearInterval(elapsedInterval);
    };
  }, [skipInitialPing, retryNonce]);

  return { status, attempt, elapsedSeconds, error, retry };
}
