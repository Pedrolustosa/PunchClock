export const INVALID_INSTANT = '—';

function toInstant(value: string | Date): Date | null {
  const time = value instanceof Date ? value.getTime() : Date.parse(value);
  return Number.isNaN(time) ? null : new Date(time);
}

function format(
  value: string | Date,
  locale: string,
  timeZone: string,
  options: Intl.DateTimeFormatOptions,
): string {
  const instant = toInstant(value);
  if (!instant) {
    return INVALID_INSTANT;
  }
  try {
    return new Intl.DateTimeFormat(locale, { ...options, timeZone }).format(instant);
  } catch {
    return INVALID_INSTANT;
  }
}

export function formatTime(iso: string, locale: string, timeZone: string): string {
  return format(iso, locale, timeZone, { hour: '2-digit', minute: '2-digit', hourCycle: 'h23' });
}

export function formatDateTime(iso: string, locale: string, timeZone: string): string {
  return format(iso, locale, timeZone, {
    dateStyle: 'short',
    timeStyle: 'short',
    hourCycle: 'h23',
  });
}

export function formatDate(iso: string, locale: string, timeZone: string): string {
  return format(iso, locale, timeZone, { dateStyle: 'short' });
}

export function formatClock(date: Date, locale: string, timeZone: string): string {
  return format(date, locale, timeZone, {
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hourCycle: 'h23',
  });
}
