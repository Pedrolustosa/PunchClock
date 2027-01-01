import { HttpErrorResponse } from '@angular/common/http';

const SECONDS_PER_MINUTE = 60;

function secondsFrom(value: string, now: number): number | null {
  const trimmed = value.trim();
  if (/^\d+$/.test(trimmed)) {
    return Number(trimmed);
  }
  const date = Date.parse(trimmed);
  return Number.isNaN(date) ? null : Math.max(0, Math.round((date - now) / 1000));
}

export function retryAfterMinutes(error: unknown, now: number = Date.now()): number | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 429) {
    return null;
  }
  const header = error.headers?.get('Retry-After');
  if (!header) {
    return null;
  }
  const seconds = secondsFrom(header, now);
  return seconds === null ? null : Math.max(1, Math.ceil(seconds / SECONDS_PER_MINUTE));
}
