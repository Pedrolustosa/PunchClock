import { HttpHeaders } from '@angular/common/http';

const SECONDS_PER_MINUTE = 60;
const POSITIVE_INTEGER = /^[1-9]\d*$/;

export function retryAfterMinutes(headers: HttpHeaders | null | undefined): number | null {
  const value = headers?.get('Retry-After')?.trim();
  if (!value || !POSITIVE_INTEGER.test(value)) {
    return null;
  }
  return Math.max(1, Math.ceil(Number(value) / SECONDS_PER_MINUTE));
}
