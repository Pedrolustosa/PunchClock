import { DOCUMENT, NgTemplateOutlet } from '@angular/common';
import { Component, OnDestroy, computed, inject, input, output, signal } from '@angular/core';
import { toObservable } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import {
  EMPTY,
  Subscription,
  catchError,
  combineLatest,
  distinctUntilChanged,
  fromEvent,
  map,
  of,
  startWith,
  switchMap,
  timer,
} from 'rxjs';
import {
  TeamToday,
  TeamTodayLoaded,
  TodayEmployee,
  TodayStatus,
} from '../../../core/models/team-dashboard.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatTime } from '../../../core/utils/time-format';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes } from '../../../core/utils/minutes';
import { TeamDashboardService } from '../team-dashboard.service';

const REFRESH_INTERVAL_MS = 60_000;

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const AWAY_STATUSES: readonly TodayStatus[] = ['Absent', 'Holiday', 'DayOff'];

const STATUS_BADGES: Record<TodayStatus, string> = {
  Working: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  OnLunch: 'bg-amber-50 text-amber-800 ring-amber-300',
  Finished: 'bg-indigo-50 text-indigo-700 ring-indigo-300',
  Late: 'bg-red-50 text-red-700 ring-red-300',
  NoShow: 'bg-rose-100 text-rose-800 ring-rose-300',
  NotStarted: 'bg-slate-100 text-slate-700 ring-slate-300',
  Absent: 'bg-sky-50 text-sky-800 ring-sky-300',
  Holiday: 'bg-violet-50 text-violet-700 ring-violet-300',
  DayOff: 'bg-slate-50 text-slate-600 ring-slate-200',
};

type StatusFilter = TodayStatus | 'away';

interface CountCard {
  filter: StatusFilter;
  label: string;
  count: number;
}

type LoadResult = { today: TeamToday } | { error: unknown };

@Component({
  selector: 'app-team-today',
  imports: [NgTemplateOutlet, RouterLink, TranslatePipe],
  templateUrl: './team-today.component.html',
  styleUrl: './team-today.component.scss',
})
export class TeamTodayComponent implements OnDestroy {
  private readonly dashboardService = inject(TeamDashboardService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly document = inject(DOCUMENT);
  private readonly subscription: Subscription;

  readonly department = input<string | null>(null);
  readonly refreshToken = input(0);
  readonly teamView = input(false);
  readonly loaded = output<TeamTodayLoaded>();

  protected readonly today = signal<TeamToday | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly updateFailed = signal(false);
  protected readonly statusFilter = signal<StatusFilter | null>(null);

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  protected readonly cards = computed<CountCard[]>(() => {
    const counts = this.today()?.counts;
    if (!counts) {
      return [];
    }
    return [
      { filter: 'Working', label: 'teamDashboard.status.Working', count: counts.working },
      { filter: 'OnLunch', label: 'teamDashboard.status.OnLunch', count: counts.onLunch },
      { filter: 'Finished', label: 'teamDashboard.status.Finished', count: counts.finished },
      { filter: 'Late', label: 'teamDashboard.status.Late', count: counts.late },
      { filter: 'NoShow', label: 'teamDashboard.status.NoShow', count: counts.noShow },
      { filter: 'NotStarted', label: 'teamDashboard.status.NotStarted', count: counts.notStarted },
      {
        filter: 'away',
        label: 'teamDashboard.today.groupAway',
        count: counts.absent + counts.holiday + counts.dayOff,
      },
    ];
  });

  protected readonly items = computed<TodayEmployee[]>(() => {
    const items = this.today()?.items ?? [];
    const filter = this.statusFilter();
    if (filter === null) {
      return items;
    }
    return items.filter((item) =>
      filter === 'away' ? AWAY_STATUSES.includes(item.status) : item.status === filter,
    );
  });

  protected readonly emptyKey = computed(() =>
    this.teamView() && this.department() === null && (this.today()?.counts.total ?? 0) === 0
      ? 'teamDashboard.noTeam'
      : 'teamDashboard.today.empty',
  );

  constructor() {
    const visible$ = fromEvent(this.document, 'visibilitychange').pipe(
      map(() => this.isVisible()),
      startWith(this.isVisible()),
      distinctUntilChanged(),
    );
    const department$ = toObservable(this.department).pipe(distinctUntilChanged());

    this.subscription = combineLatest([
      department$.pipe(map((department) => this.reset(department))),
      toObservable(this.refreshToken),
      visible$,
    ])
      .pipe(
        switchMap(([department, , visible]) =>
          visible ? timer(0, REFRESH_INTERVAL_MS).pipe(map(() => department)) : EMPTY,
        ),
        switchMap((department) =>
          this.dashboardService.today(department).pipe(
            map((today): LoadResult => ({ today })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
      )
      .subscribe((result) => this.applyResult(result));
  }

  ngOnDestroy(): void {
    this.subscription.unsubscribe();
  }

  protected toggleFilter(filter: StatusFilter): void {
    this.statusFilter.update((current) => (current === filter ? null : filter));
  }

  protected clearFilter(): void {
    this.statusFilter.set(null);
  }

  protected retry(): void {
    this.reset(this.department());
    this.dashboardService
      .today(this.department())
      .pipe(
        map((today): LoadResult => ({ today })),
        catchError((error: unknown) => of<LoadResult>({ error })),
      )
      .subscribe((result) => this.applyResult(result));
  }

  protected badgeClass(status: TodayStatus): string {
    return STATUS_BADGES[status];
  }

  protected formatTime(value: string | null): string {
    return value ? formatTime(value, this.locale(), this.workTimeZone.timeZone()) : '—';
  }

  protected formatWorked(seconds: number): string {
    return formatMinutes(seconds / 60);
  }

  private isVisible(): boolean {
    return this.document.visibilityState !== 'hidden';
  }

  private reset(department: string | null): string | null {
    this.today.set(null);
    this.loading.set(true);
    this.loadError.set(null);
    this.updateFailed.set(false);
    return department;
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      if (this.today()) {
        this.updateFailed.set(true);
      } else {
        this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      }
      return;
    }
    this.loadError.set(null);
    this.updateFailed.set(false);
    this.today.set(result.today);
    this.loaded.emit({
      date: result.today.date,
      updatedAt: new Date(),
      total: result.today.counts.total,
    });
  }
}
