// Generic interval-poll-until-terminal-status hook (TASK-4.4), reused by
// Analysis (TASK-8.13), Payment (TASK-9.8), and Report-download (TASK-10.9) polling.
"use client";

import { useEffect, useRef, useState } from "react";

export interface UsePollingOptions<T> {
  intervalMs: number;
  isTerminal: (result: T) => boolean;
  enabled?: boolean;
}

export interface UsePollingState<T> {
  data: T | null;
  error: Error | null;
  isPolling: boolean;
}

export function usePolling<T>(
  pollFn: () => Promise<T>,
  { intervalMs, isTerminal, enabled = true }: UsePollingOptions<T>,
): UsePollingState<T> {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<Error | null>(null);
  const pollFnRef = useRef(pollFn);
  const isTerminalRef = useRef(isTerminal);

  // Refs are only read from effects/callbacks below, never during render.
  useEffect(() => {
    pollFnRef.current = pollFn;
    isTerminalRef.current = isTerminal;
  });

  useEffect(() => {
    if (!enabled || error || (data !== null && isTerminalRef.current(data))) {
      return;
    }

    let cancelled = false;
    const timeoutId = setTimeout(
      async () => {
        try {
          const result = await pollFnRef.current();
          if (!cancelled) setData(result);
        } catch (cause) {
          if (!cancelled) setError(cause instanceof Error ? cause : new Error("Polling failed."));
        }
      },
      data === null ? 0 : intervalMs,
    );

    return () => {
      cancelled = true;
      clearTimeout(timeoutId);
    };
  }, [enabled, intervalMs, data, error]);

  const isPolling = enabled && !error && (data === null || !isTerminal(data));

  return { data, error, isPolling };
}
