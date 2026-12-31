import { TranslateService } from '@ngx-translate/core';
import { Notification, NotificationParams } from '../models/notification.model';
import { LanguageCode } from '../services/language.service';
import { formatMinutes } from './minutes';
import { formatRelativeTime } from './relative-time';
import { safeInternalLink } from './safe-link';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const DATE_KEYS = new Set(['workDate', 'startDate', 'endDate', 'date', 'effectiveFrom']);
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const MONTH_PATTERN = /^\d{4}-\d{2}$/;
const EMPTY_VALUE = '—';

const KIND_KEYS: Record<string, string> = {
  adjustmentKind: 'adjustments.kind',
  absenceKind: 'absences.kind',
  entryKind: 'hourBank.kind',
};

export interface NotificationText {
  message: string;
  note: string | null;
}

export interface NotificationView extends NotificationText {
  id: string;
  isRead: boolean;
  link: string | null;
  relativeTime: string;
  notification: Notification;
}

function optional(translate: TranslateService, key: string): string | null {
  const text = translate.instant(key) as unknown;
  return typeof text === 'string' && text !== key ? text : null;
}

function formatParam(
  key: string,
  value: string | number | null,
  translate: TranslateService,
  locale: string,
): string {
  if (value === null || value === '') {
    return EMPTY_VALUE;
  }
  if (typeof value === 'number') {
    return String(value);
  }
  if (DATE_KEYS.has(key) && DATE_PATTERN.test(value)) {
    return new Intl.DateTimeFormat(locale, {
      day: '2-digit',
      month: '2-digit',
      year: 'numeric',
      timeZone: 'UTC',
    }).format(new Date(`${value}T00:00:00Z`));
  }
  if (key === 'month' && MONTH_PATTERN.test(value)) {
    return new Intl.DateTimeFormat(locale, {
      month: 'long',
      year: 'numeric',
      timeZone: 'UTC',
    }).format(new Date(`${value}-01T00:00:00Z`));
  }
  const kindKey = KIND_KEYS[key];
  if (kindKey) {
    return optional(translate, `${kindKey}.${value}`) ?? value;
  }
  return value;
}

function formatParams(
  params: NotificationParams,
  translate: TranslateService,
  locale: string,
): Record<string, string> {
  const formatted: Record<string, string> = {};
  for (const [key, value] of Object.entries(params ?? {})) {
    formatted[key] = formatParam(key, value, translate, locale);
  }
  const minutes = params?.['minutes'];
  if (typeof minutes === 'number') {
    formatted['amount'] = formatMinutes(minutes);
  }
  return formatted;
}

export function describeNotification(
  notification: Notification,
  translate: TranslateService,
  language: LanguageCode,
): NotificationText {
  const locale = LOCALES[language];
  const params = formatParams(notification.params, translate, locale);
  const base =
    optional(translate, `notifications.kind.${notification.kind}`) !== null
      ? (translate.instant(`notifications.kind.${notification.kind}`, params) as string)
      : notification.kind;
  const message = params['effectiveFrom']
    ? `${base} ${translate.instant('notifications.effectiveFrom', params) as string}`
    : base;
  const rawNote = notification.params?.['note'];
  const note =
    typeof rawNote === 'string' && rawNote.trim()
      ? (translate.instant('notifications.noteLabel', { note: rawNote }) as string)
      : null;
  return { message, note };
}

export function toNotificationView(
  notification: Notification,
  translate: TranslateService,
  language: LanguageCode,
  now: Date,
): NotificationView {
  return {
    ...describeNotification(notification, translate, language),
    id: notification.id,
    isRead: notification.isRead,
    link: safeInternalLink(notification.link),
    relativeTime: formatRelativeTime(notification.createdAt, now, language),
    notification,
  };
}
