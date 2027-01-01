import { safeInternalLink } from './safe-link';

describe('safeInternalLink', () => {
  it.each(['/adjustments', '/timesheet?month=2026-11'])('accepts the internal path %s', (link) => {
    expect(safeInternalLink(link)).toBe(link);
  });

  it.each(['//evil.com', 'https://evil.com', 'javascript:alert(1)', '', 'adjustments', '/redirect?to=https://evil.com'])(
    'refuses %j',
    (link) => {
      expect(safeInternalLink(link)).toBeNull();
    },
  );

  it('refuses missing links', () => {
    expect(safeInternalLink(null)).toBeNull();
    expect(safeInternalLink(undefined)).toBeNull();
  });
});
