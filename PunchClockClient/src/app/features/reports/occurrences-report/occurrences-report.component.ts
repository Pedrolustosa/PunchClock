import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { EMPTY, Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  OCCURRENCE_TYPES,
  OCCURRENCE_TYPE_CLASSES,
  Occurrence,
  OccurrenceType,
  OccurrencesParams,
  OccurrencesReport,
  ReportFilterValue,
} from '../../../core/models/report.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes } from '../../../core/utils/minutes';
import { ExportMenuComponent } from '../../../shared/export-menu/export-menu.component';
import { ReportFiltersComponent } from '../report-filters/report-filters.component';
import { ReportService } from '../report.service';
import {
  DATE_PATTERN,
  daysBetween,
  exportFilterParams,
  filterQueryParams,
  localToday,
  parseFilters,
  parsePage,
  shiftDays,
} from '../report-query';

const PAGE_SIZE = 20;
const MAX_PERIOD_DAYS = 93;
const DEFAULT_PERIOD_DAYS = 30;

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { report: OccurrencesReport } | { error: unknown };

function parseDate(value: string | null, fallback: string, max: string): string {
  return value && DATE_PATTERN.test(value) && value <= max ? value : fallback;
}

function parseTypes(values: string[]): OccurrenceType[] {
  const types = OCCURRENCE_TYPES.filter((type) => values.includes(type));
  return types.length > 0 ? types : [...OCCURRENCE_TYPES];
}

@Component({
  selector: 'app-occurrences-report',
  imports: [ExportMenuComponent, ReportFiltersComponent, RouterLink, TranslatePipe],
  templateUrl: './occurrences-report.component.html',
  styleUrl: './occurrences-report.component.scss',
})
export class OccurrencesReportComponent {
  private readonly reportService = inject(ReportService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<OccurrencesParams | null>();

  protected readonly types = OCCURRENCE_TYPES;
  protected readonly today = localToday();
  protected readonly defaultFrom = shiftDays(this.today, -(DEFAULT_PERIOD_DAYS - 1));
  protected readonly params = signal<OccurrencesParams>({
    dateFrom: this.defaultFrom,
    dateTo: this.today,
    types: [...OCCURRENCE_TYPES],
    status: 'all',
    department: null,
    search: '',
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly report = signal<OccurrencesReport | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  protected readonly filters = computed<ReportFilterValue>(() => {
    const params = this.params();
    return { status: params.status, department: params.department, search: params.search };
  });
  protected readonly periodError = computed(() => {
    const { dateFrom, dateTo } = this.params();
    return daysBetween(dateFrom, dateTo) > MAX_PERIOD_DAYS;
  });
  protected readonly exportParams = computed(() => {
    const params = this.params();
    return {
      dateFrom: params.dateFrom,
      dateTo: params.dateTo,
      types: params.types,
      ...exportFilterParams(params),
    };
  });
  protected readonly totalPages = computed(() => Math.max(this.report()?.totalPages ?? 0, 1));

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { day: '2-digit', month: '2-digit', timeZone: 'UTC' }),
  );
  private readonly fullDateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );

  constructor() {
    this.requests
      .pipe(
        switchMap((params) =>
          params
            ? this.reportService.occurrences(params).pipe(
                map((report): LoadResult => ({ report })),
                catchError((error: unknown) => of<LoadResult>({ error })),
              )
            : EMPTY,
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));
  }

  protected load(): void {
    if (this.periodError()) {
      this.requests.next(null);
      this.loading.set(false);
      this.loadError.set(null);
      return;
    }
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected onFiltersChange(filters: ReportFilterValue): void {
    this.navigate({ ...filters, page: 1 });
  }

  protected onFromChange(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    if (DATE_PATTERN.test(value)) {
      const dateTo = this.params().dateTo < value ? value : this.params().dateTo;
      this.navigate({ dateFrom: value, dateTo, page: 1 });
    }
  }

  protected onToChange(event: Event): void {
    const value = (event.target as HTMLInputElement).value;
    if (DATE_PATTERN.test(value) && value <= this.today) {
      const dateFrom = this.params().dateFrom > value ? value : this.params().dateFrom;
      this.navigate({ dateFrom, dateTo: value, page: 1 });
    }
  }

  protected isChecked(type: OccurrenceType): boolean {
    return this.params().types.includes(type);
  }

  protected toggleType(type: OccurrenceType): void {
    const current = this.params().types;
    const types = current.includes(type)
      ? current.filter((item) => item !== type)
      : OCCURRENCE_TYPES.filter((item) => item === type || current.includes(item));
    if (types.length > 0) {
      this.navigate({ types, page: 1 });
    }
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected typeClass(type: OccurrenceType): string {
    return OCCURRENCE_TYPE_CLASSES[type];
  }

  protected dayLabel(item: Occurrence): string {
    return this.dateFormatter().format(new Date(item.date));
  }

  protected dayTitle(item: Occurrence): string {
    return this.fullDateFormatter().format(new Date(item.date));
  }

  protected value(item: Occurrence): string {
    return item.valueSeconds === null ? '—' : formatMinutes(item.valueSeconds / 60);
  }

  protected monthOf(item: Occurrence): string {
    return item.date.slice(0, 7);
  }

  private applyQuery(query: ParamMap): void {
    const dateTo = parseDate(query.get('dateTo'), this.today, this.today);
    const fallbackFrom = shiftDays(dateTo, -(DEFAULT_PERIOD_DAYS - 1));
    let dateFrom = parseDate(query.get('dateFrom'), fallbackFrom, this.today);
    if (dateFrom > dateTo) {
      dateFrom = dateTo;
    }
    this.params.set({
      ...parseFilters(query),
      dateFrom,
      dateTo,
      types: parseTypes(query.getAll('types')),
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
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

  private navigate(changes: Partial<OccurrencesParams>): void {
    const next = { ...this.params(), ...changes };
    const allTypes = next.types.length === OCCURRENCE_TYPES.length;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        dateFrom: next.dateFrom === this.defaultFrom && next.dateTo === this.today ? null : next.dateFrom,
        dateTo: next.dateTo === this.today ? null : next.dateTo,
        types: allTypes ? null : next.types,
        ...filterQueryParams(next),
        page: next.page === 1 ? null : next.page,
      },
      replaceUrl: true,
    });
  }
}
