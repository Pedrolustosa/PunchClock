import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { Employee } from '../../../core/models/employee.model';
import {
  PagedPunchLocations,
  PunchLocationItem,
  PunchLocationParams,
  REVIEW_STATUSES,
} from '../../../core/models/geolocation.model';
import { GeolocationApiService } from '../../../core/services/geolocation-api.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { LocationStatusBadgeComponent } from '../../../shared/location-status-badge/location-status-badge.component';
import { EmployeeService } from '../../employees/employee.service';
import { localToday } from '../../reports/report-query';

const PAGE_SIZE = 50;
const EMPLOYEE_PAGE_SIZE = 100;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;
const MAP_ZOOM = 18;

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { page: PagedPunchLocations } | { error: unknown };

function parseDate(value: string | null): string | null {
  return value && DATE_PATTERN.test(value) ? value : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function toQueryParams(params: PunchLocationParams): Record<string, string | number | null> {
  return {
    from: params.from,
    to: params.to,
    userId: params.userId,
    status: params.status,
    page: params.page === 1 ? null : params.page,
  };
}

@Component({
  selector: 'app-location-review',
  imports: [LocationStatusBadgeComponent, TranslatePipe],
  templateUrl: './location-review.component.html',
  styleUrl: './location-review.component.scss',
})
export class LocationReviewComponent {
  private readonly geolocationApi = inject(GeolocationApiService);
  private readonly employeeService = inject(EmployeeService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<PunchLocationParams>();

  protected readonly statuses = REVIEW_STATUSES;
  protected readonly today = localToday();
  protected readonly params = signal<PunchLocationParams>({
    from: null,
    to: null,
    userId: null,
    status: null,
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly employees = signal<Employee[]>([]);
  protected readonly result = signal<PagedPunchLocations | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  protected readonly periodFrom = computed(() => this.params().from ?? this.result()?.dateFrom ?? '');
  protected readonly periodTo = computed(() => this.params().to ?? this.result()?.dateTo ?? '');
  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly hasFilters = computed(() => {
    const params = this.params();
    return Boolean(params.from || params.to || params.userId || params.status);
  });
  protected readonly selectedEmployeeMissing = computed(() => {
    const userId = this.params().userId;
    return userId !== null && !this.employees().some((employee) => employee.id === userId);
  });

  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(LOCALES[this.languageService.currentLanguage()], {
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
          this.geolocationApi.searchPunchLocations(params).pipe(
            map((page): LoadResult => ({ page })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.employeeService
      .list({ search: '', status: 'all', page: 1, pageSize: EMPLOYEE_PAGE_SIZE })
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (page) => this.employees.set(page.items),
        error: () => this.employees.set([]),
      });

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected formatDate(value: string): string {
    return this.dateFormatter().format(new Date(`${value}T00:00:00Z`));
  }

  protected mapUrl(item: PunchLocationItem): string | null {
    if (item.latitude === null || item.longitude === null) {
      return null;
    }
    const lat = item.latitude;
    const lon = item.longitude;
    return `https://www.openstreetmap.org/?mlat=${lat}&mlon=${lon}#map=${MAP_ZOOM}/${lat}/${lon}`;
  }

  protected punchTypeLabel(type: string): string {
    const key = `punch.types.${type}`;
    const text = this.translate.instant(key) as unknown;
    return typeof text === 'string' && text !== key ? text : type;
  }

  protected onFromChange(event: Event): void {
    const from = parseDate((event.target as HTMLInputElement).value);
    const to = this.params().to ?? this.result()?.dateTo ?? null;
    this.navigate({ from, to: from && to && to < from ? null : this.params().to, page: 1 });
  }

  protected onToChange(event: Event): void {
    this.navigate({ to: parseDate((event.target as HTMLInputElement).value), page: 1 });
  }

  protected onEmployeeChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.navigate({ userId: UUID_PATTERN.test(value) ? value : null, page: 1 });
  }

  protected onStatusChange(event: Event): void {
    const value = (event.target as HTMLSelectElement).value;
    this.navigate({ status: REVIEW_STATUSES.find((item) => item === value) ?? null, page: 1 });
  }

  protected clearFilters(): void {
    this.navigate({ from: null, to: null, userId: null, status: null, page: 1 });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  private applyQuery(query: ParamMap): void {
    const userId = query.get('userId');
    const status = query.get('status');
    this.params.set({
      from: parseDate(query.get('from')),
      to: parseDate(query.get('to')),
      userId: userId && UUID_PATTERN.test(userId) ? userId : null,
      status: REVIEW_STATUSES.find((item) => item === status) ?? null,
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
    this.result.set(result.page);
  }

  private navigate(changes: Partial<PunchLocationParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }
}
