import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable, Subject, catchError, map, of, switchMap, throwError } from 'rxjs';
import {
  Blocker,
  ClosureDetail,
  ClosurePreview,
  EmployeeSnapshot,
} from '../../../core/models/closure.model';
import { WEEKDAYS, Weekday } from '../../../core/models/schedule.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatDateTime } from '../../../core/utils/time-format';
import { formatSignedDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes } from '../../../core/utils/minutes';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { ClosureService } from '../closure.service';
import { isClosableMonth, monthDate } from '../closure-months';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const SHOWN_BLOCKERS = new Set(['PendingAdjustments']);

type MonthView = { kind: 'open'; preview: ClosurePreview } | { kind: 'closed'; detail: ClosureDetail };

type LoadResult = { view: MonthView } | { error: unknown };

interface Totals {
  expectedSeconds: number;
  workedSeconds: number;
  balanceSeconds: number;
}

@Component({
  selector: 'app-closure-detail',
  imports: [ConfirmDialogComponent, RouterLink, TranslatePipe],
  templateUrl: './closure-detail.component.html',
  styleUrl: './closure-detail.component.scss',
})
export class ClosureDetailComponent {
  private readonly closureService = inject(ClosureService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<string>();

  protected readonly month = signal('');
  protected readonly view = signal<MonthView | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly confirming = signal<'close' | 'reopen' | null>(null);
  protected readonly busy = signal(false);

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  protected readonly monthLabel = computed(() => {
    const month = this.month();
    return month
      ? new Intl.DateTimeFormat(this.locale(), {
          month: 'long',
          year: 'numeric',
          timeZone: 'UTC',
        }).format(monthDate(month))
      : '';
  });

  protected readonly employees = computed<EmployeeSnapshot[]>(() => {
    const view = this.view();
    if (!view) {
      return [];
    }
    return view.kind === 'open' ? view.preview.employees : view.detail.employees;
  });

  protected readonly totals = computed<Totals>(() => {
    const view = this.view();
    if (view?.kind === 'open') {
      return view.preview.totals;
    }
    return this.employees().reduce(
      (sum, employee) => ({
        expectedSeconds: sum.expectedSeconds + employee.expectedSeconds,
        workedSeconds: sum.workedSeconds + employee.workedSeconds,
        balanceSeconds: sum.balanceSeconds + employee.balanceSeconds,
      }),
      { expectedSeconds: 0, workedSeconds: 0, balanceSeconds: 0 },
    );
  });

  protected readonly blockers = computed<Blocker[]>(() => {
    const view = this.view();
    return view?.kind === 'open'
      ? view.preview.blockers.filter((blocker) => SHOWN_BLOCKERS.has(blocker.code))
      : [];
  });

  protected readonly closedInfo = computed(() => {
    const view = this.view();
    if (view?.kind !== 'closed') {
      return null;
    }
    return {
      date: formatDateTime(view.detail.closure.closedAt, this.locale(), this.workTimeZone.timeZone()),
      name: view.detail.closure.closedByName,
    };
  });

  constructor() {
    this.requests
      .pipe(
        switchMap((month) =>
          this.fetch(month).pipe(
            map((view): LoadResult => ({ view })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      const month = params.get('month');
      if (!isClosableMonth(month)) {
        void this.router.navigate(['/closures']);
        return;
      }
      this.month.set(month as string);
      this.view.set(null);
      this.notice.set(null);
      this.actionError.set(null);
      this.load();
    });
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.month());
  }

  protected hours(seconds: number): string {
    return formatMinutes(Math.floor(seconds / 60));
  }

  protected signed(seconds: number): string {
    return formatSignedDuration(seconds);
  }

  protected toneClass(seconds: number): string {
    if (seconds > 0) {
      return 'text-emerald-700';
    }
    return seconds < 0 ? 'text-red-700' : 'text-slate-700';
  }

  protected scheduleSummary(employee: EmployeeSnapshot): string {
    return this.translate.instant('closures.detail.scheduleSummary', {
      start: employee.startTime.slice(0, 5),
      end: employee.endTime.slice(0, 5),
      lunch: employee.lunchMinutes,
      tolerance: employee.toleranceMinutes,
      days: this.daysLabel(employee.workDays),
    }) as string;
  }

  protected ask(action: 'close' | 'reopen'): void {
    this.notice.set(null);
    this.actionError.set(null);
    this.confirming.set(action);
  }

  protected cancelConfirm(): void {
    if (!this.busy()) {
      this.confirming.set(null);
    }
  }

  protected confirm(): void {
    const action = this.confirming();
    if (!action) {
      return;
    }
    this.busy.set(true);
    const request: Observable<unknown> =
      action === 'close'
        ? this.closureService.close(this.month())
        : this.closureService.reopen(this.month());
    request.subscribe({
      next: () => {
        this.busy.set(false);
        this.confirming.set(null);
        this.notice.set(action === 'close' ? 'closures.closed' : 'closures.reopened');
        this.load();
      },
      error: (error: unknown) => {
        this.busy.set(false);
        this.confirming.set(null);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
        this.load();
      },
    });
  }

  private daysLabel(workDays: Weekday[]): string {
    const indexes = WEEKDAYS.map((day, index) => (workDays.includes(day) ? index : -1)).filter(
      (index) => index >= 0,
    );
    const short = (index: number) =>
      (this.translate.instant(`schedule.daysShort.${WEEKDAYS[index]}`) as string).toLocaleLowerCase(
        this.locale(),
      );
    const consecutive = indexes.every((index, position) => index === indexes[0] + position);
    if (indexes.length > 2 && consecutive) {
      return `${short(indexes[0])}–${short(indexes[indexes.length - 1])}`;
    }
    return indexes.map(short).join(', ');
  }

  private fetch(month: string): Observable<MonthView> {
    return this.closureService.detail(month).pipe(
      map((detail): MonthView => ({ kind: 'closed', detail })),
      catchError((error: unknown) =>
        error instanceof HttpErrorResponse && error.status === 404
          ? this.closureService
              .preview(month)
              .pipe(map((preview): MonthView => ({ kind: 'open', preview })))
          : throwError(() => error),
      ),
    );
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.view.set(result.view);
  }
}
