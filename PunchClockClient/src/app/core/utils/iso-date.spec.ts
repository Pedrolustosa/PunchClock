import { FormControl } from '@angular/forms';
import { dateWithin } from '../validators/schedule.validators';
import { formatIsoDate, formatMonthKey, shiftDays } from './iso-date';

describe('iso-date', () => {
  it('formats plain dates without shifting the day', () => {
    expect(formatIsoDate('2026-12-01', 'pt-BR')).toBe('01/12/2026');
    expect(formatIsoDate('2026-12-01', 'en-US')).toBe('12/01/2026');
  });

  it('formats month keys', () => {
    expect(formatMonthKey('2026-11', 'pt-BR')).toBe('11/2026');
  });

  it('shifts days across years', () => {
    expect(shiftDays('2026-12-31', 366)).toBe('2028-01-01');
  });

  it('rejects dates outside the allowed range', () => {
    const validator = dateWithin('2000-01-02', '2027-12-31');

    expect(validator(new FormControl('2000-01-01'))).toEqual({
      dateRange: { min: '2000-01-02', max: '2027-12-31' },
    });
    expect(validator(new FormControl('2000-01-02'))).toBeNull();
    expect(validator(new FormControl('2028-01-01'))).not.toBeNull();
  });
});
