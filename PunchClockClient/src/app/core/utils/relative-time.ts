import { LanguageCode } from '../services/language.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const MINUTE = 60;
const HOUR = 60 * MINUTE;
const DAY = 24 * HOUR;
const WEEK = 7 * DAY;
const MONTH = 30 * DAY;
const YEAR = 365 * DAY;

export function formatRelativeTime(value: string, now: Date, language: LanguageCode): string {
  const time = new Date(value).getTime();
  if (Number.isNaN(time)) {
    return '';
  }
  const formatter = new Intl.RelativeTimeFormat(LOCALES[language], { numeric: 'auto' });
  const seconds = Math.round((time - now.getTime()) / 1000);
  const elapsed = Math.abs(seconds);
  if (elapsed < MINUTE) {
    return formatter.format(0, 'second');
  }
  if (elapsed < HOUR) {
    return formatter.format(Math.trunc(seconds / MINUTE), 'minute');
  }
  if (elapsed < DAY) {
    return formatter.format(Math.trunc(seconds / HOUR), 'hour');
  }
  if (elapsed < WEEK) {
    return formatter.format(Math.trunc(seconds / DAY), 'day');
  }
  if (elapsed < MONTH) {
    return formatter.format(Math.trunc(seconds / WEEK), 'week');
  }
  if (elapsed < YEAR) {
    return formatter.format(Math.trunc(seconds / MONTH), 'month');
  }
  return formatter.format(Math.trunc(seconds / YEAR), 'year');
}
