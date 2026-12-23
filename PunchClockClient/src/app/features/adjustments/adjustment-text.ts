import { TranslateService } from '@ngx-translate/core';
import { Adjustment, PUNCH_TYPE_LABEL_KEYS } from '../../core/models/adjustment.model';

export function describeAdjustment(
  item: Adjustment,
  translate: TranslateService,
  formatTime: (value: string | null) => string,
): string {
  const type = item.punchType
    ? (translate.instant(PUNCH_TYPE_LABEL_KEYS[item.punchType]) as string)
    : '—';
  const current = formatTime(item.currentPunchedAt);
  const requested = formatTime(item.requestedAt);
  switch (item.kind) {
    case 'Add':
      return translate.instant('adjustments.detail.add', { type, time: requested }) as string;
    case 'Change':
      return translate.instant('adjustments.detail.change', {
        type,
        from: current,
        to: requested,
      }) as string;
    default:
      return translate.instant('adjustments.detail.remove', { type, time: current }) as string;
  }
}
