import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { retryAfterMinutes } from './retry-after';

function tooMany(retryAfter?: string, status = 429): HttpErrorResponse {
  const headers = retryAfter === undefined ? new HttpHeaders() : new HttpHeaders({ 'Retry-After': retryAfter });
  return new HttpErrorResponse({ status, headers });
}

describe('retryAfterMinutes', () => {
  it.each([
    ['600', 10],
    ['601', 11],
    ['59', 1],
    ['1', 1],
    ['0', 1],
    ['3600', 60],
  ])('turns %s seconds into %i minutes', (header, minutes) => {
    expect(retryAfterMinutes(tooMany(header))).toBe(minutes);
  });

  it('reads an HTTP date', () => {
    const now = Date.parse('2027-01-01T12:00:00Z');

    expect(retryAfterMinutes(tooMany('Fri, 01 Jan 2027 12:05:30 GMT'), now)).toBe(6);
  });

  it.each([undefined, '', 'soon'])('returns null without a usable header (%j)', (header) => {
    expect(retryAfterMinutes(tooMany(header))).toBeNull();
  });

  it('ignores other statuses and errors', () => {
    expect(retryAfterMinutes(tooMany('600', 503))).toBeNull();
    expect(retryAfterMinutes(new Error('x'))).toBeNull();
  });
});
