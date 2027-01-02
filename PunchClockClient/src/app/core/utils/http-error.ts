import { HttpErrorResponse } from '@angular/common/http';
import { TranslateService } from '@ngx-translate/core';
import { ProblemDetails, ProblemParams } from '../models/auth.model';
import { retryAfterMinutes } from './retry-after';

const TRANSLATED_STATUSES = [0, 401, 403, 404, 409, 429];
const CODED_STATUSES = [400, 403, 404, 409, 503];
const CODE_FORMAT = /^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)+$/;
const MONTH_CLOSED_CODE = 'month.closed';
const CLOSED_MONTH_PATTERN = /(\d{4})-(\d{2})/;

export type TranslateFn = (key: string, params?: ProblemParams) => string;

function problemOf(error: HttpErrorResponse): ProblemDetails | null {
  const body: unknown = error.error;
  return body !== null && typeof body === 'object' ? (body as ProblemDetails) : null;
}

function textParams(params: unknown): ProblemParams {
  if (params === null || typeof params !== 'object') {
    return {};
  }
  return Object.fromEntries(
    Object.entries(params).filter(
      ([, value]) => typeof value === 'string' || typeof value === 'number',
    ),
  ) as ProblemParams;
}

function serverText(problem: ProblemDetails | null): string | null {
  const text = problem?.errors?.[0]?.message ?? problem?.detail;
  return typeof text === 'string' && text.trim() ? text : null;
}

function statusKey(status: number): string {
  return TRANSLATED_STATUSES.includes(status) ? `errors.http.${status}` : 'errors.http.generic';
}

function validCode(problem: ProblemDetails | null): string | null {
  const code = problem?.code;
  return typeof code === 'string' && CODE_FORMAT.test(code) ? code : null;
}

export function closedMonthOf(error: unknown): string | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 409) {
    return null;
  }
  const problem = problemOf(error);
  const code = validCode(problem);
  if (code !== null && code !== MONTH_CLOSED_CODE) {
    return null;
  }
  const closed = problem?.errors?.find((item) => item.field === 'month');
  const match = closed ? CLOSED_MONTH_PATTERN.exec(closed.message) : null;
  return match ? `${match[2]}/${match[1]}` : null;
}

export function codedErrorMessage(error: unknown, translate: TranslateFn): string | null {
  if (!(error instanceof HttpErrorResponse) || !CODED_STATUSES.includes(error.status)) {
    return null;
  }
  const problem = problemOf(error);
  const code = validCode(problem);
  if (code === null) {
    return null;
  }
  const key = `errors.code.${code}`;
  const translated = translate(key, textParams(problem?.params));
  if (translated && translated !== key) {
    return translated;
  }
  return serverText(problem) ?? translate(statusKey(error.status));
}

export function resolveHttpErrorMessage(error: unknown, translate: TranslateService): string {
  const translateFn: TranslateFn = (key, params) => translate.instant(key, params) as string;
  if (!(error instanceof HttpErrorResponse)) {
    return translateFn('errors.http.generic');
  }

  const closedMonth = closedMonthOf(error);
  if (closedMonth) {
    return translateFn('errors.http.monthClosed', { month: closedMonth });
  }

  const coded = codedErrorMessage(error, translateFn);
  if (coded !== null) {
    return coded;
  }

  if (error.status === 400 || error.status === 422) {
    const message = serverText(problemOf(error));
    if (message) {
      return message;
    }
  }

  if (error.status === 429) {
    const minutes = retryAfterMinutes(error.headers);
    if (minutes !== null) {
      return translateFn('errors.http.429WithWait', { minutes });
    }
  }

  return translateFn(statusKey(error.status));
}

export function translatedErrorMessage(error: unknown, translate: TranslateService): string | null {
  return codedErrorMessage(error, (key, params) => translate.instant(key, params) as string);
}
