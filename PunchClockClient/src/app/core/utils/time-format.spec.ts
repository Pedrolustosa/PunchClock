import { INVALID_INSTANT, formatClock, formatDate, formatDateTime, formatTime } from './time-format';

describe('formatTime', () => {
  it.each([
    ['2027-01-01T11:00:00Z', 'America/Recife', '08:00'],
    ['2027-01-01T11:00:00Z', 'UTC', '11:00'],
    ['2027-01-01T11:00:00Z', 'Asia/Tokyo', '20:00'],
    ['2027-01-01T02:30:00Z', 'America/Recife', '23:30'],
    ['2027-01-01T00:05:00Z', 'UTC', '00:05'],
    ['2027-01-01T11:00:00.123456Z', 'America/Recife', '08:00'],
    ['2027-01-01T08:00:00-03:00', 'America/Recife', '08:00'],
  ])('shows %s in %s as %s', (iso, timeZone, expected) => {
    expect(formatTime(iso, 'pt-BR', timeZone)).toBe(expected);
  });

  it.each(['pt-BR', 'en-US'])('uses 24 hours in %s', (locale) => {
    expect(formatTime('2027-01-01T18:45:00Z', locale, 'America/Recife')).toBe('15:45');
    expect(formatTime('2027-01-01T03:15:00Z', locale, 'America/Recife')).toBe('00:15');
  });

  it.each(['', 'not-a-date', '2027-13-45T99:00:00Z'])('shows a dash for %j', (iso) => {
    expect(formatTime(iso, 'pt-BR', 'America/Recife')).toBe(INVALID_INSTANT);
  });

  it('shows a dash for an unknown time zone instead of throwing', () => {
    expect(formatTime('2027-01-01T11:00:00Z', 'pt-BR', 'Mars/Olympus')).toBe(INVALID_INSTANT);
  });
});

describe('formatDateTime', () => {
  it('uses the date of the company time zone across midnight', () => {
    expect(formatDateTime('2027-01-01T02:30:00Z', 'pt-BR', 'America/Recife')).toBe(
      '31/12/2026, 23:30',
    );
    expect(formatDateTime('2027-01-01T02:30:00Z', 'pt-BR', 'UTC')).toBe('01/01/2027, 02:30');
  });

  it('uses 24 hours in English too', () => {
    expect(formatDateTime('2027-01-01T18:45:00Z', 'en-US', 'America/Recife')).toBe('1/1/27, 15:45');
  });

  it('shows a dash for an invalid instant', () => {
    expect(formatDateTime('x', 'pt-BR', 'UTC')).toBe(INVALID_INSTANT);
  });
});

describe('formatDate', () => {
  it('uses the day of the company time zone', () => {
    expect(formatDate('2027-01-01T02:30:00Z', 'pt-BR', 'America/Recife')).toBe('31/12/2026');
    expect(formatDate('2027-01-01T02:30:00Z', 'pt-BR', 'Asia/Tokyo')).toBe('01/01/2027');
  });

  it('shows a dash for an invalid instant', () => {
    expect(formatDate('x', 'pt-BR', 'UTC')).toBe(INVALID_INSTANT);
  });
});

describe('formatClock', () => {
  it.each([
    ['America/Recife', '08:00:05'],
    ['UTC', '11:00:05'],
    ['Asia/Tokyo', '20:00:05'],
  ])('shows the clock in %s', (timeZone, expected) => {
    const instant = new Date('2027-01-01T11:00:05Z');

    expect(formatClock(instant, 'pt-BR', timeZone)).toBe(expected);
    expect(formatClock(instant, 'en-US', timeZone)).toBe(expected);
  });

  it('shows a dash for an invalid date', () => {
    expect(formatClock(new Date(Number.NaN), 'pt-BR', 'UTC')).toBe(INVALID_INSTANT);
  });
});
