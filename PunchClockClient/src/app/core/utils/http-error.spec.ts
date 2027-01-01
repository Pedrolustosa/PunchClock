import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { TranslateService } from '@ngx-translate/core';
import { resolveHttpErrorMessage } from './http-error';

const translate = { instant: (key: string) => key } as unknown as TranslateService;

describe('resolveHttpErrorMessage', () => {
  it('explains rate limiting instead of a generic failure', () => {
    const error = new HttpErrorResponse({ status: 429 });

    expect(resolveHttpErrorMessage(error, translate)).toBe('errors.http.429');
  });

  it('tells how long to wait when the server sends Retry-After', () => {
    const withParams = {
      instant: (key: string, params?: { minutes: number }) => `${key}:${params?.minutes}`,
    } as unknown as TranslateService;
    const error = new HttpErrorResponse({
      status: 429,
      headers: new HttpHeaders({ 'Retry-After': '899' }),
    });

    expect(resolveHttpErrorMessage(error, withParams)).toBe('errors.http.429WithWait:15');
  });

  it('keeps the plain rate limit message when Retry-After is not a number of seconds', () => {
    const error = new HttpErrorResponse({
      status: 429,
      headers: new HttpHeaders({ 'Retry-After': 'Fri, 01 Jan 2027 12:05:30 GMT' }),
    });

    expect(resolveHttpErrorMessage(error, translate)).toBe('errors.http.429');
  });

  it('falls back to the generic message for unknown statuses', () => {
    expect(resolveHttpErrorMessage(new HttpErrorResponse({ status: 502 }), translate)).toBe(
      'errors.http.generic',
    );
  });
});
