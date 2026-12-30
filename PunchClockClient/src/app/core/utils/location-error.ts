import { HttpErrorResponse } from '@angular/common/http';
import { LOCATION_ERROR_CODES, LocationErrorCode } from '../models/geolocation.model';
import { ProblemDetails } from '../models/auth.model';

export function locationErrorCodeOf(error: unknown): LocationErrorCode | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 400) {
    return null;
  }
  const problem = error.error as ProblemDetails | null;
  const field = problem?.errors?.[0]?.field;
  return LOCATION_ERROR_CODES.find((code) => code === field) ?? null;
}
