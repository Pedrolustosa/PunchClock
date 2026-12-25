import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  MONTHLY_SUMMARY_SORTS,
  MonthlySummaryParams,
  MonthlySummaryReport,
  MonthlySummarySort,
  ReportFilterValue,
} from '../../../core/models/report.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { formatSignedDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes } from '../../../core/utils/minutes';
import { ExportMenuComponent } from '../../../shared/export-menu/export-menu.component';
import { ReportFiltersComponent } from '../report-filters/report-filters.component';
import { ReportService } from '../report.service';
import {
  MONTH_PATTERN,
  balanceClass,
  exportFilterParams,
  filterQueryParams,
  localMonth,
  parseChoice,
  parseDirection,
  parseFilters,
  shiftMonth,
} from '../report-query';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { report: MonthlySummaryReport } | { error: unknown };

interface Column {
  sort: MonthlySummarySort;
  label: string;
  numeric: boolean;
}

@Component({
  selector: 'app-monthly-summary-report',
  imports: [ExportMenuComponent, ReportFiltersComponent, RouterLink, TranslatePipe],
  templateUrl: './monthly-summary-report.component.html',
  styleUrl: './monthly-summary-report.component.scss',
})
export class MonthlySummaryReportComponent {
  private readonly reportService = inject(ReportService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<MonthlySummaryParams>();

  protected readonly columns: readonly Column[] = [
    { sort: 'name', label: 'reports.monthly.columns.employee', numeric: false },
    { sort: 'expected', label: 'reports.monthly.columns.expected', numeric: true },
    { sort: 'worked', label: 'reports.monthly.columns.worked', numeric: true },
    { sort: 'balance', label: 'reports.monthly.columns.balance', numeric: true },
    { sort: 'overtime', label: 'reports.monthly.columns.overtime', numeric: true },
    { sort: 'absences', label: 'reports.monthly.columns.absences', numeric: true },
    { sort: 'late', label: 'reports.monthly.columns.late', numeric: true },
    { sort: 'incomplete', label: 'reports.monthly.columns.incomplete', numeric: true },
  ];
  protected readonly currentMonth = localMonth();
  protected readonly params = signal<MonthlySummaryParams>({
    month: this.currentMonth,
    status: 'all',
    department: null,
    search: '',
    sortBy: 'name',
    direction: 'asc',
  });
  protected readonly report = signal<MonthlySummaryReport | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  protected readonly filters = computed<ReportFilterValue>(() => {
    const params = this.params();
    return { status: params.status, department: params.department, search: params.search };
  });
  protected readonly exportParams = computed(() => {
    const params = this.params();
    return {
      month: params.month,
      ...exportFilterParams(params),
      sortBy: params.sortBy,
      direction: params.direction,
    };
  });
  protected readonly isCurrentMonth = computed(() => this.params().month === this.currentMonth);
  protected readonly canGoNext = computed(() => this.params().month < this.currentMonth);

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  constructor() {
    this.requests
      .pipe(
        switchMap((params) =>
          this.reportService.monthlySummary(params).pipe(
            map((report): LoadResult => ({ report })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected onFiltersChange(filters: ReportFilterValue): void {
    this.navigate(filters);
  }

  protected shiftMonth(delta: number): void {
    const month = shiftMonth(this.params().month, delta);
    if (month <= this.currentMonth) {
      this.navigate({ month });
    }
  }

  protected onMonthInput(event: Event): void {
    const month = (event.target as HTMLInputElement).value;
    if (MONTH_PATTERN.test(month) && month <= this.currentMonth) {
      this.navigate({ month });
    }
  }

  protected sortBy(sort: MonthlySummarySort): void {
    const params = this.params();
    const direction = params.sortBy === sort && params.direction === 'asc' ? 'desc' : 'asc';
    this.navigate({ sortBy: sort, direction });
  }

  protected ariaSort(sort: MonthlySummarySort): 'ascending' | 'descending' | 'none' {
    const params = this.params();
    if (params.sortBy !== sort) {
      return 'none';
    }
    return params.direction === 'asc' ? 'ascending' : 'descending';
  }

  protected sortIndicator(sort: MonthlySummarySort): string {
    const state = this.ariaSort(sort);
    return state === 'ascending' ? '▲' : state === 'descending' ? '▼' : '';
  }

  protected hours(seconds: number): string {
    return formatMinutes(seconds / 60);
  }

  protected signed(seconds: number): string {
    return formatSignedDuration(seconds);
  }

  protected balanceClass(seconds: number): string {
    return balanceClass(seconds);
  }

  protected monthLabel(month: string): string {
    const [year, monthNumber] = month.split('-').map(Number);
    return new Intl.DateTimeFormat(this.locale(), {
      month: 'long',
      year: 'numeric',
      timeZone: 'UTC',
    }).format(new Date(Date.UTC(year, monthNumber - 1, 1)));
  }

  private applyQuery(query: ParamMap): void {
    const month = query.get('month');
    this.params.set({
      ...parseFilters(query),
      month: month && MONTH_PATTERN.test(month) && month <= this.currentMonth ? month : this.currentMonth,
      sortBy: parseChoice(query.get('sortBy'), MONTHLY_SUMMARY_SORTS, 'name'),
      direction: parseDirection(query.get('direction')),
    });
    this.load();
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.report.set(result.report);
  }

  private navigate(changes: Partial<MonthlySummaryParams>): void {
    const next = { ...this.params(), ...changes };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        month: next.month === this.currentMonth ? null : next.month,
        ...filterQueryParams(next),
        sortBy: next.sortBy === 'name' ? null : next.sortBy,
        direction: next.direction === 'asc' ? null : next.direction,
      },
      replaceUrl: true,
    });
  }
}
