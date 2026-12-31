import { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';
import { parseWallTime } from '../utils/minutes';

export const scheduleRules: ValidatorFn = (group: AbstractControl): ValidationErrors | null => {
  const start = parseWallTime(group.get('startTime')?.value as string | null);
  const end = parseWallTime(group.get('endTime')?.value as string | null);
  const lunch = group.get('lunchMinutes')?.value as number | null;
  if (start === null || end === null) {
    return null;
  }
  if (end <= start) {
    return { endAfterStart: true };
  }
  if (typeof lunch === 'number' && lunch >= end - start) {
    return { lunchTooLong: true };
  }
  return null;
};

export const atLeastOneChecked: ValidatorFn = (
  group: AbstractControl,
): ValidationErrors | null => {
  const values = Object.values(group.value as Record<string, boolean>);
  return values.some(Boolean) ? null : { minDays: true };
};

export function dateWithin(min: string, max: string): ValidatorFn {
  return (control: AbstractControl): ValidationErrors | null => {
    const value = control.value as string | null;
    if (!value) {
      return null;
    }
    return value < min || value > max ? { dateRange: { min, max } } : null;
  };
}
