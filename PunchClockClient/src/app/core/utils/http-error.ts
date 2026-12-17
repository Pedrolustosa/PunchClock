import { HttpErrorResponse } from '@angular/common/http';
import { TranslateService } from '@ngx-translate/core';
import { ProblemDetails } from '../models/auth.model';

const TRANSLATED_STATUSES = [0, 401, 403, 404, 409];

export function resolveHttpErrorMessage(error: unknown, translate: TranslateService): string {
  if (!(error instanceof HttpErrorResponse)) {
    return translate.instant('errors.http.generic') as string;
  }

  if (error.status === 400 || error.status === 422) {
    const problem = error.error as ProblemDetails | null;
    const message = problem?.errors?.[0]?.message ?? problem?.detail;
    if (message) {
      return message;
    }
  }

  const key = TRANSLATED_STATUSES.includes(error.status)
    ? `errors.http.${error.status}`
    : 'errors.http.generic';
  return translate.instant(key) as string;
}
