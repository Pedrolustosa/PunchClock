import { TranslateService } from '@ngx-translate/core';
import { Notification } from '../models/notification.model';
import { describeNotification } from './notification-text';

const translate = {
  instant: (key: string, params?: Record<string, string>) =>
    params ? `${key}(${Object.values(params).join('|')})` : `T:${key}`,
} as unknown as TranslateService;

function changed(params: Record<string, string>): Notification {
  return { kind: 'ScheduleChanged', params } as unknown as Notification;
}

describe('describeNotification', () => {
  it('keeps the schedule message when it starts today', () => {
    const text = describeNotification(changed({ startTime: '08:00', endTime: '15:00' }), translate, 'pt');

    expect(text.message).toBe('notifications.kind.ScheduleChanged(08:00|15:00)');
  });

  it('adds the formatted start date of a scheduled change', () => {
    const text = describeNotification(
      changed({ startTime: '08:00', endTime: '15:00', effectiveFrom: '2027-01-04' }),
      translate,
      'pt',
    );

    expect(text.message).toBe(
      'notifications.kind.ScheduleChanged(08:00|15:00|04/01/2027) notifications.effectiveFrom(08:00|15:00|04/01/2027)',
    );
  });
});
