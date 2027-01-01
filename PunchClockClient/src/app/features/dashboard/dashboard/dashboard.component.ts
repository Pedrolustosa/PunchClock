import { DOCUMENT } from '@angular/common';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, filter, fromEvent, interval, map, of, switchMap } from 'rxjs';
import { LocationStatus } from '../../../core/models/geolocation.model';
import { DayStatus, PUNCH_TYPES, PunchType, TodayPunches } from '../../../core/models/punch.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatTime } from '../../../core/utils/time-format';
import { LocationStatusBadgeComponent } from '../../../shared/location-status-badge/location-status-badge.component';
import { PunchService } from '../../punch/punch.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const STATUS_BADGES: Record<DayStatus, string> = {
  NotStarted: 'bg-slate-100 text-slate-700 ring-slate-300',
  Working: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  OnLunch: 'bg-amber-50 text-amber-800 ring-amber-300',
  Finished: 'bg-indigo-50 text-indigo-700 ring-indigo-300',
};

const STATUS_DOTS: Record<DayStatus, string> = {
  NotStarted: 'bg-slate-400',
  Working: 'bg-emerald-500',
  OnLunch: 'bg-amber-500',
  Finished: 'bg-indigo-500',
};

interface TimelineStep {
  type: PunchType;
  punchedAt: string | null;
  locationStatus: LocationStatus | null;
  locationSiteName: string | null;
  next: boolean;
}

type LoadResult = { today: TodayPunches } | { error: unknown };

@Component({
  selector: 'app-dashboard',
  imports: [LocationStatusBadgeComponent, RouterLink, TranslatePipe],
  templateUrl: './dashboard.component.html',
  styleUrl: './dashboard.component.scss',
})
export class DashboardComponent implements OnInit {
  private readonly punchService = inject(PunchService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly document = inject(DOCUMENT);
  private readonly reload = new Subject<void>();

  protected readonly today = signal<TodayPunches | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  private readonly fetchedAt = signal(Date.now());
  private readonly tick = signal(Date.now());
  private readonly elapsed = computed(() =>
    Math.max(0, Math.floor((this.tick() - this.fetchedAt()) / 1000)),
  );

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { dateStyle: 'full', timeZone: 'UTC' }),
  );

  protected readonly status = computed<DayStatus>(
    () => this.today()?.summary.status ?? 'NotStarted',
  );
  protected readonly statusBadge = computed(() => STATUS_BADGES[this.status()]);
  protected readonly statusDot = computed(() => STATUS_DOTS[this.status()]);

  protected readonly workedSeconds = computed(() => {
    const summary = this.today()?.summary;
    if (!summary) {
      return 0;
    }
    return summary.workedSeconds + (summary.status === 'Working' ? this.elapsed() : 0);
  });

  protected readonly lunchSeconds = computed(() => {
    const summary = this.today()?.summary;
    if (!summary) {
      return 0;
    }
    return summary.lunchSeconds + (summary.status === 'OnLunch' ? this.elapsed() : 0);
  });

  protected readonly worked = computed(() => formatDuration(this.workedSeconds()));
  protected readonly lunch = computed(() => formatDuration(this.lunchSeconds()));

  protected readonly workDate = computed(() => {
    const today = this.today();
    return today ? this.dateFormatter().format(new Date(today.workDate)) : '';
  });

  protected readonly firstEntry = computed(() => {
    const firstEntryAt = this.today()?.summary.firstEntryAt;
    return firstEntryAt ? this.formatTime(firstEntryAt) : null;
  });

  protected readonly timeline = computed<TimelineStep[]>(() => {
    const today = this.today();
    const nextType = today?.allowedTypes[0] ?? null;
    return PUNCH_TYPES.map((type) => {
      const punch = today?.punches.find((item) => item.type === type);
      return {
        type,
        punchedAt: punch?.punchedAt ?? null,
        locationStatus: punch?.locationStatus ?? null,
        locationSiteName: punch?.locationSiteName ?? null,
        next: type === nextType,
      };
    });
  });

  constructor() {
    interval(1000)
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.tick.set(Date.now()));

    fromEvent(this.document, 'visibilitychange')
      .pipe(
        filter(() => this.document.visibilityState === 'visible'),
        takeUntilDestroyed(),
      )
      .subscribe(() => this.reload.next());

    this.reload
      .pipe(
        switchMap(() =>
          this.punchService.loadToday().pipe(
            map((today): LoadResult => ({ today })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));
  }

  ngOnInit(): void {
    this.loadToday();
  }

  protected loadToday(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.reload.next();
  }

  protected formatTime(value: string): string {
    return formatTime(value, this.locale(), this.workTimeZone.timeZone());
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    const now = Date.now();
    this.fetchedAt.set(now);
    this.tick.set(now);
    this.loadError.set(null);
    this.today.set(result.today);
  }
}
