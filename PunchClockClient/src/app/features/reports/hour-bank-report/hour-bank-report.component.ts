import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  BALANCE_SORTS,
  BalanceSort,
  BalancesParams,
  BalancesReport,
  ReportFilterValue,
} from '../../../core/models/report.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { formatSignedDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ExportMenuComponent } from '../../../shared/export-menu/export-menu.component';
import { ReportFiltersComponent } from '../report-filters/report-filters.component';
import { ReportService } from '../report.service';
import {
  balanceClass,
  exportFilterParams,
  filterQueryParams,
  parseChoice,
  parseDirection,
  parseFilters,
} from '../report-query';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { report: BalancesReport } | { error: unknown };

@Component({
  selector: 'app-hour-bank-report',
  imports: [ExportMenuComponent, ReportFiltersComponent, RouterLink, TranslatePipe],
  templateUrl: './hour-bank-report.component.html',
  styleUrl: './hour-bank-report.component.scss',
})
export class HourBankReportComponent {
  private readonly reportService = inject(ReportService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<BalancesParams>();

  protected readonly params = signal<BalancesParams>({
    status: 'all',
    department: null,
    search: '',
    sortBy: 'name',
    direction: 'asc',
  });
  protected readonly report = signal<BalancesReport | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  protected readonly filters = computed<ReportFilterValue>(() => {
    const params = this.params();
    return { status: params.status, department: params.department, search: params.search };
  });

  protected readonly exportParams = computed(() => {
    const params = this.params();
    return {
      ...exportFilterParams(params),
      sortBy: params.sortBy,
      direction: params.direction,
    };
  });

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly monthFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { month: 'short', year: 'numeric', timeZone: 'UTC' }),
  );

  constructor() {
    this.requests
      .pipe(
        switchMap((params) =>
          this.reportService.balances(params).pipe(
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

  protected sortBy(sort: BalanceSort): void {
    const params = this.params();
    const direction = params.sortBy === sort && params.direction === 'asc' ? 'desc' : 'asc';
    this.navigate({ sortBy: sort, direction });
  }

  protected ariaSort(sort: BalanceSort): 'ascending' | 'descending' | 'none' {
    const params = this.params();
    if (params.sortBy !== sort) {
      return 'none';
    }
    return params.direction === 'asc' ? 'ascending' : 'descending';
  }

  protected sortIndicator(sort: BalanceSort): string {
    const state = this.ariaSort(sort);
    return state === 'ascending' ? '▲' : state === 'descending' ? '▼' : '';
  }

  protected signed(seconds: number): string {
    return formatSignedDuration(seconds);
  }

  protected balanceClass(seconds: number): string {
    return balanceClass(seconds);
  }

  protected sinceLabel(since: string | null): string {
    if (!since) {
      return '—';
    }
    const [year, month] = since.split('-').map(Number);
    return this.monthFormatter().format(new Date(Date.UTC(year, month - 1, 1)));
  }

  private applyQuery(query: ParamMap): void {
    this.params.set({
      ...parseFilters(query),
      sortBy: parseChoice(query.get('sortBy'), BALANCE_SORTS, 'name'),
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

  private navigate(changes: Partial<BalancesParams>): void {
    const next = { ...this.params(), ...changes };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        ...filterQueryParams(next),
        sortBy: next.sortBy === 'name' ? null : next.sortBy,
        direction: next.direction === 'asc' ? null : next.direction,
      },
      replaceUrl: true,
    });
  }
}
