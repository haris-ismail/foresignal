import { AxiosError } from "axios";

export function isDemoFallbackError(error: unknown): boolean {
  if (!(error instanceof AxiosError)) {
    return false;
  }

  const status = error.response?.status;
  if (!status) {
    return true;
  }

  return [404, 405, 500, 501, 502, 503, 504].includes(status);
}

export async function withDemoFallback<T>(
  request: () => Promise<T>,
  fallback: () => T | Promise<T>
): Promise<T> {
  try {
    return await request();
  } catch (error) {
    if (!isDemoFallbackError(error)) {
      throw error;
    }
    // Loud warning so a backend regression doesn't silently look like working
    // data. Originally this swap was silent — that hid CP-era endpoint
    // breakage during the build-up. Keeping the fallback for resilience but
    // making it visible.
    const status =
      error instanceof AxiosError ? error.response?.status ?? "no-response" : "unknown";
    const url =
      error instanceof AxiosError ? error.config?.url ?? "?" : "?";
    // eslint-disable-next-line no-console
    console.warn(
      `[demoFallback] Backend ${url} returned ${status}; using mock data. ` +
        `Check the API before trusting this view.`,
    );
    return await fallback();
  }
}

export function assertCredential(
  value: string | undefined | null,
  label: string
): void {
  if (!value || !value.trim()) {
    throw new Error(`${label} is required.`);
  }
}

export async function simulateLatency(ms: number = 250): Promise<void> {
  await new Promise((resolve) => window.setTimeout(resolve, ms));
}
