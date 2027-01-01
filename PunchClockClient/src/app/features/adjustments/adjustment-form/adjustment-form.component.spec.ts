import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { Punch, PunchType } from '../../../core/models/punch.model';
import { Timesheet } from '../../../core/models/timesheet.model';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { TimesheetService } from '../../timesheet/timesheet.service';
import { AdjustmentService } from '../adjustment.service';
import { AdjustmentFormComponent } from './adjustment-form.component';

function punch(id: string, type: PunchType, punchedAt: string): Punch {
  return {
    id,
    type,
    punchedAt,
    workDate: '2026-12-14',
    origin: 'Clock',
    locationStatus: 'NotCollected',
    locationSiteName: null,
  };
}

function sheet(timeZone: string): Timesheet {
  return {
    userId: 'u1',
    fullName: 'Ana Souza',
    month: '2026-12',
    timeZone,
    days: [
      {
        date: '2026-12-14',
        weekday: 'Monday',
        isWorkDay: true,
        isToday: false,
        isFuture: false,
        punches: [
          punch('p1', 'Entry', '2026-12-14T11:00:00Z'),
          punch('p2', 'Exit', '2026-12-14T20:30:00Z'),
        ],
        workedSeconds: 0,
        lunchSeconds: 0,
        isIncomplete: false,
        expectedSeconds: 0,
        balanceSeconds: 0,
        lateSeconds: 0,
        earlyLeaveSeconds: 0,
        countsForBalance: true,
        absence: null,
        isUnjustifiedAbsence: false,
        holiday: null,
      },
    ],
    totals: {
      workedSeconds: 0,
      daysWithRecords: 1,
      incompleteDays: 0,
      expectedSeconds: 0,
      balanceSeconds: 0,
      overtimeSeconds: 0,
      deficitSeconds: 0,
      lateSeconds: 0,
      earlyLeaveSeconds: 0,
      countedDays: 1,
      absenceDays: 0,
      unjustifiedAbsenceDays: 0,
      holidayDays: 0,
    },
    closure: null,
  };
}

async function render(timeZone: string, workTimeZone?: string): Promise<RouterTestingHarness> {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'adjustments/new', component: AdjustmentFormComponent }]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      useWorkTimeZone(workTimeZone),
      { provide: TimesheetService, useValue: { loadMine: vi.fn(() => of(sheet(timeZone))) } },
      { provide: AdjustmentService, useValue: { create: vi.fn() } },
    ],
  });
  usePortuguese();
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl('/adjustments/new?date=2026-12-14', AdjustmentFormComponent);
  harness.detectChanges();
  return harness;
}

function listTimes(harness: RouterTestingHarness, selector: string): string[] {
  return Array.from(
    harness.routeNativeElement?.querySelectorAll(`${selector} li span.font-mono`) ?? [],
    (item) => item.textContent?.trim() ?? '',
  );
}

function chooseChange(harness: RouterTestingHarness): HTMLSelectElement {
  const radio = harness.routeNativeElement?.querySelector<HTMLInputElement>('input[data-kind="Change"]');
  radio?.click();
  harness.detectChanges();
  const select = harness.routeNativeElement?.querySelector<HTMLSelectElement>('#adjustmentTarget');
  if (!select) {
    throw new Error('No target select');
  }
  return select;
}

describe('AdjustmentFormComponent time zone', () => {
  beforeEach(() => {
    vi.useFakeTimers({ toFake: ['Date'] });
    vi.setSystemTime(new Date('2026-12-20T15:00:00Z'));
  });

  afterEach(() => vi.useRealTimers());

  it('shows the punches of the day in the company time zone', async () => {
    const harness = await render('America/Recife');

    expect(listTimes(harness, '.before-list')).toEqual(['08:00', '17:30']);
  });

  it('lists the punches to change with the company time', async () => {
    const harness = await render('America/Recife');

    const select = chooseChange(harness);
    const labels = Array.from(select.options, (option) => option.textContent ?? '');

    expect(labels.some((label) => label.includes('08:00'))).toBe(true);
    expect(labels.some((label) => label.includes('17:30'))).toBe(true);
  });

  it('fills the new time with the company time of the chosen punch', async () => {
    const harness = await render('America/Recife');

    const select = chooseChange(harness);
    select.value = 'p2';
    select.dispatchEvent(new Event('change'));
    harness.detectChanges();
    const input = harness.routeNativeElement?.querySelector<HTMLInputElement>('#adjustmentNewTime');

    expect(input?.value).toBe('17:30');
  });

  it('lets the time zone of the timesheet win', async () => {
    const harness = await render('Asia/Tokyo', 'America/Recife');

    expect(listTimes(harness, '.before-list')).toEqual(['20:00', '05:30']);
  });
});
