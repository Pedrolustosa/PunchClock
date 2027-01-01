import { COMPANY_ROLES, LEADER_ROLES, hasAnyRole } from '../../../core/models/user.model';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { TeamSummary, TeamTodayLoaded } from '../../../core/models/team-dashboard.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatTime } from '../../../core/utils/time-format';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ReportService } from '../../reports/report.service';
import { localToday } from '../../reports/report-query';
import { AttendanceChartComponent } from '../attendance-chart/attendance-chart.component';
import { TeamDashboardService } from '../team-dashboard.service';
import { TeamKpisComponent } from '../team-kpis/team-kpis.component';
import { TeamTodayComponent } from '../team-today/team-today.component';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type SummaryResult = { summary: TeamSummary } | { error: unknown };

@Component({
  selector: 'app-team-dashboard-page',
  imports: [AttendanceChartComponent, TeamKpisComponent, TeamTodayComponent, TranslatePipe],
  templateUrl: './team-dashboard-page.component.html',
  styleUrl: './team-dashboard-page.component.scss',
})
export class TeamDashboardPageComponent {
  private readonly dashboardService = inject(TeamDashboardService);
  private readonly reportService = inject(ReportService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly summaryRequests = new Subject<string | null>();
  private initialized = false;

  protected readonly department = signal<string | null>(null);
  protected readonly departments = signal<string[]>([]);
  protected readonly refreshToken = signal(0);
  protected readonly summary = signal<TeamSummary | null>(null);
  protected readonly summaryLoading = signal(true);
  protected readonly summaryError = signal<string | null>(null);
  protected readonly lastToday = signal<TeamTodayLoaded | null>(null);

  protected readonly teamView = computed(() => {
    const user = this.authService.currentUser();
    return hasAnyRole(user, LEADER_ROLES) && !hasAnyRole(user, COMPANY_ROLES);
  });
  protected readonly subtitleKey = computed(() =>
    this.teamView() ? 'teamDashboard.subtitleTeam' : 'teamDashboard.subtitle',
  );
  protected readonly noTeam = computed(
    () => this.teamView() && this.department() === null && this.lastToday()?.total === 0,
  );
  protected readonly referenceDate = computed(() => this.lastToday()?.date ?? localToday());

  protected readonly updatedAt = computed(() => {
    const loaded = this.lastToday();
    return loaded
      ? formatTime(
          loaded.updatedAt.toISOString(),
          LOCALES[this.languageService.currentLanguage()],
          this.workTimeZone.timeZone(),
        )
      : null;
  });

  constructor() {
    this.reportService
      .filters()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (filters) => this.departments.set(filters.departments),
        error: () => this.departments.set([]),
      });

    this.summaryRequests
      .pipe(
        switchMap((department) =>
          this.dashboardService.summary(department).pipe(
            map((summary): SummaryResult => ({ summary })),
            catchError((error: unknown) => of<SummaryResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applySummary(result));

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      const department = query.get('department')?.trim() || null;
      if (this.initialized && department === this.department()) {
        return;
      }
      this.initialized = true;
      this.department.set(department);
      this.lastToday.set(null);
      this.summary.set(null);
      this.loadSummary();
    });
  }

  protected onDepartmentChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { department: value || null },
      queryParamsHandling: 'merge',
    });
  }

  protected refresh(): void {
    this.refreshToken.update((value) => value + 1);
    this.loadSummary();
  }

  protected loadSummary(): void {
    this.summaryLoading.set(true);
    this.summaryError.set(null);
    this.summaryRequests.next(this.department());
  }

  protected onTodayLoaded(loaded: TeamTodayLoaded): void {
    this.lastToday.set(loaded);
  }

  private applySummary(result: SummaryResult): void {
    this.summaryLoading.set(false);
    if ('error' in result) {
      this.summaryError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.summaryError.set(null);
    this.summary.set(result.summary);
  }
}
