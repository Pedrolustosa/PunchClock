import { HttpErrorResponse, provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { Observable, of, throwError } from 'rxjs';
import { Punch, PunchType } from '../../../core/models/punch.model';
import { Timesheet, TimesheetDay } from '../../../core/models/timesheet.model';
import { User, UserRole } from '../../../core/models/user.model';
import { AuthService } from '../../../core/services/auth.service';
import { textOf } from '../../../../testing/dom';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { makeUser } from '../../../../testing/users';
import { TimesheetService } from '../timesheet.service';
import { TimesheetPageComponent } from './timesheet-page.component';

const NOW = new Date('2026-12-15T15:00:00Z');
const HOUR = 3600;

function punch(type: PunchType, punchedAt: string): Punch {
  return {
    id: `${type}-${punchedAt}`,
    type,
    punchedAt,
    workDate: punchedAt.slice(0, 10),
    origin: 'Clock',
    locationStatus: 'NotCollected',
    locationSiteName: null,
  };
}

function day(date: string, punches: Punch[] = [], overrides: Partial<TimesheetDay> = {}): TimesheetDay {
  return {
    date,
    weekday: 'Tuesday',
    isWorkDay: true,
    isToday: false,
    isFuture: false,
    punches,
    workedSeconds: punches.length ? 8 * HOUR : 0,
    lunchSeconds: 0,
    isIncomplete: false,
    expectedSeconds: 8 * HOUR,
    balanceSeconds: 0,
    lateSeconds: 0,
    earlyLeaveSeconds: 0,
    countsForBalance: true,
    absence: null,
    isUnjustifiedAbsence: false,
    holiday: null,
    ...overrides,
  };
}

function timesheet(month: string, userId: string, fullName: string, days: TimesheetDay[]): Timesheet {
  const worked = days.reduce((total, item) => total + item.workedSeconds, 0);
  return {
    userId,
    fullName,
    month,
    timeZone: 'America/Recife',
    days,
    totals: {
      workedSeconds: worked,
      daysWithRecords: days.filter((item) => item.punches.length).length,
      incompleteDays: 0,
      expectedSeconds: 16 * HOUR,
      balanceSeconds: worked - 16 * HOUR,
      overtimeSeconds: 0,
      deficitSeconds: Math.max(0, 16 * HOUR - worked),
      lateSeconds: 0,
      earlyLeaveSeconds: 0,
      countedDays: days.length,
      absenceDays: 0,
      unjustifiedAbsenceDays: 0,
      holidayDays: 0,
    },
    closure: null,
  };
}

const ENTRY_AT = '2026-11-03T11:02:00Z';
const EXIT_AT = '2026-11-03T20:07:00Z';
const NOVEMBER = timesheet('2026-11', 'u1', 'Ana Souza', [
  day('2026-11-03', [punch('Entry', ENTRY_AT), punch('Exit', EXIT_AT)]),
  day('2026-11-04'),
]);

interface Setup {
  roles?: UserRole[];
  mine?: () => Observable<Timesheet>;
  employee?: () => Observable<Timesheet>;
  workTimeZone?: string;
}

async function render(url: string, setup: Setup = {}) {
  const user: User = makeUser(setup.roles ?? ['Employee']);
  const service = {
    loadMine: vi.fn((month: string | null) =>
      setup.mine ? setup.mine() : of({ ...NOVEMBER, month: month ?? '2026-12' }),
    ),
    loadEmployee: vi.fn((userId: string, month: string | null) =>
      setup.employee
        ? setup.employee()
        : of({ ...NOVEMBER, userId, fullName: 'Bruno Lima', month: month ?? '2026-12' }),
    ),
  };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'timesheet', component: TimesheetPageComponent }]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      { provide: TimesheetService, useValue: service },
      { provide: AuthService, useValue: { currentUser: signal(user).asReadonly() } },
      useWorkTimeZone(setup.workTimeZone),
    ],
  });
  usePortuguese();
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url, TimesheetPageComponent);
  harness.detectChanges();
  return { harness, service, router: TestBed.inject(Router) };
}

function totals(harness: RouterTestingHarness): Record<string, string> {
  const cards = harness.routeNativeElement?.querySelectorAll('.summary-card') ?? [];
  return Object.fromEntries(
    Array.from(cards, (card) => Array.from(card.children, (part) => part.textContent?.trim() ?? '')),
  );
}

function sheetTimes(harness: RouterTestingHarness): (string | null | undefined)[][] {
  return Array.from(
    harness.routeNativeElement?.querySelectorAll<HTMLTimeElement>('.sheet-table td time') ?? [],
    (item) => [item.getAttribute('datetime'), item.textContent?.trim()],
  );
}

function clickByLabel(harness: RouterTestingHarness, label: string): void {
  const button = harness.routeNativeElement?.querySelector<HTMLButtonElement>(`button[aria-label="${label}"]`);
  if (!button) {
    throw new Error(`No button ${label}`);
  }
  button.click();
}

describe('TimesheetPageComponent', () => {
  beforeEach(() => vi.useFakeTimers({ now: NOW, toFake: ['Date'] }));

  afterEach(() => vi.useRealTimers());

  it('loads the month from the query params and shows the totals', async () => {
    const { harness, service } = await render('/timesheet?month=2026-11');

    expect(service.loadMine).toHaveBeenCalledWith('2026-11');
    expect(totals(harness)).toMatchObject({
      'Total trabalhado': '8h 00min',
      'Previsto no mês': '16h 00min',
      'Saldo do mês': '\u22128h 00min',
      'Horas em falta': '8h 00min',
      'Dias com registro': '1',
    });
    expect(textOf(harness.fixture)).toContain('Sem registros');
  });

  it('loads the current month in the company time zone when no month is given', async () => {
    const { service, harness } = await render('/timesheet');

    expect(service.loadMine).toHaveBeenCalledWith(null);
    const month = harness.routeNativeElement?.querySelector<HTMLInputElement>('#timesheetMonth');
    expect(month?.value).toBe('2026-12');
    expect(month?.max).toBe('2026-12');
  });

  it('formats punch times in the time zone sent with the timesheet', async () => {
    const { harness } = await render('/timesheet?month=2026-11');

    expect(sheetTimes(harness)).toEqual([
      [ENTRY_AT, '08:02'],
      [EXIT_AT, '17:07'],
    ]);
  });

  it('lets the timesheet time zone win over the company one', async () => {
    const { harness } = await render('/timesheet?month=2026-11', { workTimeZone: 'Asia/Tokyo' });

    expect(sheetTimes(harness)).toEqual([
      [ENTRY_AT, '08:02'],
      [EXIT_AT, '17:07'],
    ]);
  });

  it('follows another time zone when the timesheet sends it', async () => {
    const { harness } = await render('/timesheet?month=2026-11', {
      mine: () => of({ ...NOVEMBER, timeZone: 'Asia/Tokyo' }),
    });

    expect(sheetTimes(harness)).toEqual([
      [ENTRY_AT, '20:02'],
      [EXIT_AT, '05:07'],
    ]);
  });

  it('shows the closing date in the timesheet time zone', async () => {
    const { harness } = await render('/timesheet?month=2026-11', {
      mine: () =>
        of({
          ...NOVEMBER,
          closure: { closedAt: '2026-12-01T02:30:00Z', closedByName: 'Helena Rocha' },
        } as Timesheet),
    });
    const badge = harness.routeNativeElement?.querySelector('[title*="Helena Rocha"]');

    expect(badge?.getAttribute('title')).toContain('30/11/2026');
  });

  it('moves between months through the query params and never past the current month', async () => {
    const { harness, service, router } = await render('/timesheet?month=2026-11');

    clickByLabel(harness, 'Mês anterior');
    await harness.fixture.whenStable();
    expect(router.url).toBe('/timesheet?month=2026-10');
    expect(service.loadMine).toHaveBeenLastCalledWith('2026-10');

    await harness.navigateByUrl('/timesheet?month=2026-12');
    harness.detectChanges();
    const next = harness.routeNativeElement?.querySelector<HTMLButtonElement>('button[aria-label="Próximo mês"]');
    expect(next?.disabled).toBe(true);
  });

  it('lets a reviewer switch employee through the query params', async () => {
    const { harness, service, router } = await render('/timesheet?month=2026-11', { roles: ['Manager'] });

    harness.fixture.debugElement
      .query((element) => element.name === 'app-employee-picker')
      .triggerEventHandler('selectedChange', 'u2');
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(router.url).toBe('/timesheet?month=2026-11&userId=u2');
    expect(service.loadEmployee).toHaveBeenLastCalledWith('u2', '2026-11');
    expect(textOf(harness.fixture)).toContain('Bruno Lima');
  });

  it('ignores another user id for an employee', async () => {
    const { service } = await render('/timesheet?month=2026-11&userId=u2');

    expect(service.loadEmployee).not.toHaveBeenCalled();
    expect(service.loadMine).toHaveBeenCalledWith('2026-11');
  });

  it('shows the error and retries', async () => {
    let fail = true;
    const { harness, service } = await render('/timesheet?month=2026-11', {
      mine: () => (fail ? throwError(() => new HttpErrorResponse({ status: 403 })) : of(NOVEMBER)),
    });

    expect(textOf(harness.fixture)).toContain('Não foi possível carregar o espelho de ponto.');
    expect(textOf(harness.fixture)).toContain('Você não tem permissão para executar esta ação.');

    fail = false;
    Array.from(harness.routeNativeElement?.querySelectorAll('button') ?? [])
      .find((button) => button.textContent?.trim() === 'Tentar novamente')
      ?.click();
    harness.detectChanges();

    expect(service.loadMine).toHaveBeenCalledTimes(2);
    expect(totals(harness)['Total trabalhado']).toBe('8h 00min');
  });

  it('shows an empty month with zero totals', async () => {
    const empty = timesheet('2026-11', 'u1', 'Ana Souza', [day('2026-11-03'), day('2026-11-04')]);
    const { harness } = await render('/timesheet?month=2026-11', { mine: () => of(empty) });

    expect(totals(harness)).toMatchObject({ 'Total trabalhado': '0h 00min', 'Dias com registro': '0' });
    expect(harness.routeNativeElement?.querySelectorAll('.sheet-table time[datetime^="2026-11-03T"]')).toHaveLength(0);
    expect(textOf(harness.fixture).match(/Sem registros/g)?.length).toBeGreaterThanOrEqual(2);
  });
});
