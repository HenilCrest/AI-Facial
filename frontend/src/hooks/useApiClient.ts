// Hook wrapping the shared API client (TASK-4.4) with loading/error state,
// reused by every module's data-fetching components instead of hand-rolled state.
"use client";

import { useCallback, useState } from "react";
import { ApiError } from "@/services/apiClient";

export interface UseApiClientState<T> {
  data: T | null;
  error: ApiError | null;
  isLoading: boolean;
}

export function useApiClient<T, Args extends unknown[]>(
  apiFn: (...args: Args) => Promise<T>,
): UseApiClientState<T> & { execute: (...args: Args) => Promise<T> } {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const [isLoading, setIsLoading] = useState(false);

  const execute = useCallback(
    async (...args: Args): Promise<T> => {
      setIsLoading(true);
      setError(null);
      try {
        const result = await apiFn(...args);
        setData(result);
        return result;
      } catch (cause) {
        const apiError =
          cause instanceof ApiError ? cause : new ApiError("An unexpected error occurred.", 0);
        setError(apiError);
        throw apiError;
      } finally {
        setIsLoading(false);
      }
    },
    [apiFn],
  );

  return { data, error, isLoading, execute };
}
