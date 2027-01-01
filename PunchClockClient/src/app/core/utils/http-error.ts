import { HttpErrorResponse } from '@angular/common/http';
import { TranslateService } from '@ngx-translate/core';
import { ProblemDetails } from '../models/auth.model';
import { retryAfterMinutes } from './retry-after';

const TRANSLATED_STATUSES = [0, 401, 403, 404, 409, 429];
const CLOSED_MONTH_PATTERN = /(\d{4})-(\d{2})/;

export function closedMonthOf(error: unknown): string | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 409) {
    return null;
  }
  const problem = error.error as ProblemDetails | null;
  const closed = problem?.errors?.find((item) => item.field === 'month');
  const match = closed ? CLOSED_MONTH_PATTERN.exec(closed.message) : null;
  return match ? `${match[2]}/${match[1]}` : null;
}

export function resolveHttpErrorMessage(error: unknown, translate: TranslateService): string {
  if (!(error instanceof HttpErrorResponse)) {
    return translate.instant('errors.http.generic') as string;
  }

  const closedMonth = closedMonthOf(error);
  if (closedMonth) {
    return translate.instant('errors.http.monthClosed', { month: closedMonth }) as string;
  }

  if (error.status === 400 || error.status === 422) {
    const problem = error.error as ProblemDetails | null;
    const message = problem?.errors?.[0]?.message ?? problem?.detail;
    if (message) {
      return message;
    }
  }

  if (error.status === 429) {
    const minutes = retryAfterMinutes(error.headers);
    if (minutes !== null) {
      return translate.instant('errors.http.429WithWait', { minutes }) as string;
    }
  }

  const key = TRANSLATED_STATUSES.includes(error.status)
    ? `errors.http.${error.status}`
    : 'errors.http.generic';
  return translate.instant(key) as string;
}
