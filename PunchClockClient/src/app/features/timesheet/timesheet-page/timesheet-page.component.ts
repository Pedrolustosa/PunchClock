import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable, Subject, catchError, map, of, switchMap } from 'rxjs';
import { ADJUSTMENT_WINDOW_DAYS } from '../../../core/constants/adjustments';
import { ABSENCE_KIND_CLASSES } from '../../../core/models/absence.model';
import { PUNCH_TYPES, PunchType } from '../../../core/models/punch.model';
import { Timesheet, TimesheetDay } from '../../../core/models/timesheet.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { formatSignedDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ExportMenuComponent } from '../../../shared/export-menu/export-menu.component';
import { formatMinutes } from '../../../core/utils/minutes';
import { ScheduleService } from '../../schedules/schedule.service';
import { TimesheetService } from '../timesheet.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const COLUMN_KEYS: Record<PunchType, string> = {
  Entry: 'timesheet.columns.entry',
  LunchStart: 'timesheet.columns.lunchStart',
  LunchEnd: 'timesheet.columns.lunchEnd',
  Exit: 'timesheet.columns.exit',
};

const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

type DayStatusBadge = 'incomplete' | 'noRecords' | 'today' | 'unjustifiedAbsence' | null;

interface TimesheetRequest {
  month: string | null;
  userId: string | null;
}

interface Deviation {
  key: string;
  duration: string;
}

interface EmployeeOption {
  id: string;
  label: string;
}

type LoadResult = { timesheet: Timesheet } | { error: unknown };

function monthOf(date: Date, timeZone?: string): string {
  const parts = new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    timeZone,
  }).formatToParts(date);
  const year = parts.find((part) => part.type === 'year')?.value ?? '';
  const month = parts.find((part) => part.type === 'month')?.value ?? '';
  return `${year}-${month}`;
}

function todayIn(timeZone?: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone,
  }).format(new Date());
}

function shiftDays(date: string, days: number): string {
  const [year, month, day] = date.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
}

function shiftMonth(month: string, delta: number): string {
  const [year, monthNumber] = month.split('-').map(Number);
  const shifted = new Date(Date.UTC(year, monthNumber - 1 + delta, 1));
  return `${shifted.getUTCFullYear()}-${String(shifted.getUTCMonth() + 1).padStart(2, '0')}`;
}

@Component({
  selector: 'app-timesheet-page',
  imports: [ExportMenuComponent, NgTemplateOutlet, RouterLink, TranslatePipe],
  templateUrl: './timesheet-page.component.html',
  styleUrl: './timesheet-page.component.scss',
})
export class TimesheetPageComponent {
  private readonly timesheetService = inject(TimesheetService);
  private readonly scheduleService = inject(ScheduleService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<TimesheetRequest>();

  protected readonly punchTypes = PUNCH_TYPES;
  protected readonly columnKeys = COLUMN_KEYS;
  protected readonly timesheet = signal<Timesheet | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly request = signal<TimesheetRequest>({ month: null, userId: null });
  protected readonly employees = signal<EmployeeOption[]>([]);

  private readonly timeZone = signal<string | undefined>(undefined);

  protected readonly currentUserId = computed(() => this.authService.currentUser()?.id ?? '');
  protected readonly isAdmin = computed(
    () => this.authService.currentUser()?.roles.includes('Admin') ?? false,
  );
  protected readonly currentMonth = computed(() => monthOf(new Date(), this.timeZone()));
  protected readonly selectedMonth = computed(() => this.request().month ?? this.currentMonth());
  protected readonly selectedUserId = computed(
    () => this.request().userId ?? this.currentUserId(),
  );
  protected readonly canGoNext = computed(() => this.selectedMonth() < this.currentMonth());
  protected readonly isOwnTimesheet = computed(
    () => this.timesheet()?.userId === this.currentUserId(),
  );
  protected readonly exportEndpoint = computed(() => {
    const userId = this.timesheet()?.userId;
    return !userId || userId === this.currentUserId()
      ? '/api/exports/timesheet/me'
      : `/api/exports/timesheet/${userId}`;
  });
  protected readonly exportParams = computed(() => ({
    month: this.timesheet()?.month ?? this.selectedMonth(),
  }));
  private readonly adjustmentStart = computed(() =>
    shiftDays(todayIn(this.timeZone()), -ADJUSTMENT_WINDOW_DAYS),
  );

  protected readonly employeeOptions = computed<EmployeeOption[]>(() => {
    const options = this.employees();
    const timesheet = this.timesheet();
    if (!timesheet || options.some((option) => option.id === timesheet.userId)) {
      return options;
    }
    return [...options, { id: timesheet.userId, label: timesheet.fullName }];
  });

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly timeFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { hour: '2-digit', minute: '2-digit' }),
  );
  private readonly dayFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), { day: '2-digit', month: '2-digit', timeZone: 'UTC' }),
  );
  private readonly monthFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }),
  );

  protected readonly monthLabel = computed(() => {
    const month = this.timesheet()?.month ?? this.selectedMonth();
    if (!MONTH_PATTERN.test(month)) {
      return month;
    }
    const [year, monthNumber] = month.split('-').map(Number);
    return this.monthFormatter().format(new Date(Date.UTC(year, monthNumber - 1, 1)));
  });

  protected readonly closure = computed(() => this.timesheet()?.closure ?? null);
  protected readonly closureTooltip = computed(() => {
    const closure = this.closure();
    if (!closure) {
      return '';
    }
    const date = new Intl.DateTimeFormat(this.locale(), { dateStyle: 'short' }).format(
      new Date(closure.closedAt),
    );
    return this.translate.instant('timesheet.monthClosedTooltip', {
      date,
      name: closure.closedByName,
    });
  });

  protected readonly hasAdjustedPunches = computed(
    () =>
      this.timesheet()?.days.some((day) =>
        day.punches.some((punch) => punch.origin === 'Adjustment'),
      ) ?? false,
  );
  protected readonly totalWorked = computed(() =>
    formatMinutes((this.timesheet()?.totals.workedSeconds ?? 0) / 60),
  );
  protected readonly totalExpected = computed(() =>
    formatMinutes((this.timesheet()?.totals.expectedSeconds ?? 0) / 60),
  );
  protected readonly totalBalance = computed(() =>
    formatSignedDuration(this.timesheet()?.totals.balanceSeconds ?? 0),
  );
  protected readonly totalOvertime = computed(() =>
    formatMinutes((this.timesheet()?.totals.overtimeSeconds ?? 0) / 60),
  );
  protected readonly totalDeficit = computed(() =>
    formatMinutes((this.timesheet()?.totals.deficitSeconds ?? 0) / 60),
  );
  protected readonly totalLate = computed(() =>
    formatMinutes((this.timesheet()?.totals.lateSeconds ?? 0) / 60),
  );

  constructor() {
    this.requests
      .pipe(
        switchMap((request) =>
          this.load(request).pipe(
            map((timesheet): LoadResult => ({ timesheet })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      this.request.set({
        month: query.get('month') || null,
        userId: this.isAdmin() ? query.get('userId') || null : null,
      });
      this.reload();
    });

    if (this.isAdmin()) {
      this.scheduleService
        .loadAll()
        .pipe(takeUntilDestroyed())
        .subscribe({
          next: (items) =>
            this.employees.set(
              items.map(({ user }) => ({ id: user.id, label: `${user.fullName} — ${user.email}` })),
            ),
          error: () => this.employees.set([]),
        });
    }
  }

  protected reload(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.request());
  }

  protected goToMonth(month: string): void {
    if (MONTH_PATTERN.test(month) && month <= this.currentMonth()) {
      this.navigate({ month });
    }
  }

  protected shiftMonth(delta: number): void {
    this.goToMonth(shiftMonth(this.selectedMonth(), delta));
  }

  protected onMonthInput(event: Event): void {
    this.goToMonth((event.target as HTMLInputElement).value);
  }

  protected onEmployeeChange(event: Event): void {
    const userId = (event.target as HTMLSelectElement).value;
    this.navigate({ userId: userId === this.currentUserId() ? null : userId });
  }

  protected print(): void {
    window.print();
  }

  protected punchTime(day: TimesheetDay, type: PunchType): string | null {
    const punch = day.punches.find((item) => item.type === type);
    return punch ? this.timeFormatter().format(new Date(punch.punchedAt)) : null;
  }

  protected isAdjusted(day: TimesheetDay, type: PunchType): boolean {
    return day.punches.some((item) => item.type === type && item.origin === 'Adjustment');
  }

  protected punchedAt(day: TimesheetDay, type: PunchType): string | null {
    return day.punches.find((item) => item.type === type)?.punchedAt ?? null;
  }

  protected dayLabel(day: TimesheetDay): string {
    return this.dayFormatter().format(new Date(day.date));
  }

  protected worked(day: TimesheetDay): string | null {
    return day.punches.length > 0 ? formatMinutes(day.workedSeconds / 60) : null;
  }

  protected expected(day: TimesheetDay): string | null {
    return day.countsForBalance ? formatMinutes(day.expectedSeconds / 60) : null;
  }

  protected balance(day: TimesheetDay): string | null {
    return day.countsForBalance ? formatSignedDuration(day.balanceSeconds) : null;
  }

  protected balanceClass(seconds: number): string {
    if (Math.abs(seconds) < 60) {
      return 'text-slate-900';
    }
    return seconds > 0 ? 'text-emerald-700' : 'text-red-700';
  }

  protected deviations(day: TimesheetDay): Deviation[] {
    if (!day.countsForBalance) {
      return [];
    }
    const items: Deviation[] = [];
    if (day.lateSeconds > 0) {
      items.push({ key: 'timesheet.deviation.late', duration: formatMinutes(day.lateSeconds / 60) });
    }
    if (day.earlyLeaveSeconds > 0) {
      items.push({
        key: 'timesheet.deviation.earlyLeave',
        duration: formatMinutes(day.earlyLeaveSeconds / 60),
      });
    }
    return items;
  }

  protected canAdjust(day: TimesheetDay): boolean {
    return (
      !this.closure() &&
      this.isOwnTimesheet() &&
      !day.isFuture &&
      day.date >= this.adjustmentStart()
    );
  }

  protected absenceClass(day: TimesheetDay): string {
    return day.absence ? ABSENCE_KIND_CLASSES[day.absence.kind] : '';
  }

  protected isExcused(day: TimesheetDay): boolean {
    return !!day.absence && day.absence.kind !== 'Compensation';
  }

  protected canRegisterAbsence(day: TimesheetDay): boolean {
    return !this.closure() && this.isAdmin() && day.isUnjustifiedAbsence;
  }

  protected statusOf(day: TimesheetDay): DayStatusBadge {
    if (day.isIncomplete) {
      return 'incomplete';
    }
    if (day.isToday) {
      return 'today';
    }
    if (day.isUnjustifiedAbsence) {
      return 'unjustifiedAbsence';
    }
    if (
      !day.isFuture &&
      day.isWorkDay &&
      day.punches.length === 0 &&
      !day.absence &&
      !day.holiday
    ) {
      return 'noRecords';
    }
    return null;
  }

  private load(request: TimesheetRequest): Observable<Timesheet> {
    return request.userId && request.userId !== this.currentUserId()
      ? this.timesheetService.loadEmployee(request.userId, request.month)
      : this.timesheetService.loadMine(request.month);
  }

  private navigate(changes: Partial<TimesheetRequest>): void {
    const next = { ...this.request(), ...changes };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { month: next.month, userId: next.userId },
    });
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.timesheet.set(null);
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.timeZone.set(result.timesheet.timeZone);
    this.timesheet.set(result.timesheet);
  }
}
