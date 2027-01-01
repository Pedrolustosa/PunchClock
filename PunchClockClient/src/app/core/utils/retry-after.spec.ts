import { HttpHeaders } from '@angular/common/http';
import { retryAfterMinutes } from './retry-after';

function headers(value?: string): HttpHeaders {
  return value === undefined ? new HttpHeaders() : new HttpHeaders({ 'Retry-After': value });
}

describe('retryAfterMinutes', () => {
  it.each([
    ['899', 15],
    ['900', 15],
    ['901', 16],
    ['1', 1],
    ['600', 10],
    ['61', 2],
    [' 120 ', 2],
  ])('turns %j seconds into %i minutes', (value, minutes) => {
    expect(retryAfterMinutes(headers(value))).toBe(minutes);
  });

  it.each(['0', '-5', 'abc', '1.5', '', 'Fri, 01 Jan 2027 12:05:30 GMT'])(
    'returns null for %j',
    (value) => {
      expect(retryAfterMinutes(headers(value))).toBeNull();
    },
  );

  it('returns null without the header or the headers', () => {
    expect(retryAfterMinutes(headers())).toBeNull();
    expect(retryAfterMinutes(null)).toBeNull();
    expect(retryAfterMinutes(undefined)).toBeNull();
  });
});
