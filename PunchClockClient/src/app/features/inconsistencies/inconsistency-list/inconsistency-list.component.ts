import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { Employee } from '../../../core/models/employee.model';
import {
  Finding,
  FindingListParams,
  INCONSISTENCY_CODES,
  InconsistencyCode,
  PagedFindings,
  SEVERITIES,
  Severity,
} from '../../../core/models/inconsistency.model';
import { InconsistencyService } from '../../../core/services/inconsistency.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { EmployeeService } from '../../employees/employee.service';
import { ReportService } from '../../reports/report.service';
import { localToday } from '../../reports/report-query';
import { DismissDialogComponent } from '../dismiss-dialog/dismiss-dialog.component';
import { FindingRowComponent } from '../finding-row/finding-row.component';

const PAGE_SIZE = 50;
const EMPLOYEE_PAGE_SIZE = 100;
const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const UUID_PATTERN = /^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { page: PagedFindings } | { error: unknown };

interface FindingGroup {
  date: string;
  items: Finding[];
}

function parseDate(value: string | null): string | null {
  return value && DATE_PATTERN.test(value) ? value : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function parseOption<T extends string>(value: string | null, options: readonly T[]): T | null {
  return options.find((option) => option === value) ?? null;
}

function keyOf(finding: Finding): string {
  return `${finding.userId}:${finding.workDate}:${finding.code}`;
}

function toQueryParams(params: FindingListParams): Record<string, string | number | null> {
  return {
    from: params.from,
    to: params.to,
    userId: params.userId,
    department: params.department,
    severity: params.severity,
    code: params.code,
    includeDismissed: params.includeDismissed ? 'true' : null,
    page: params.page === 1 ? null : params.page,
  };
}

@Component({
  selector: 'app-inconsistency-list',
  imports: [ConfirmDialogComponent, DismissDialogComponent, FindingRowComponent, TranslatePipe],
  templateUrl: './inconsistency-list.component.html',
  styleUrl: './inconsistency-list.component.scss',
})
export class InconsistencyListComponent {
  private readonly inconsistencyService = inject(InconsistencyService);
  private readonly employeeService = inject(EmployeeService);
  private readonly reportService = inject(ReportService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<FindingListParams>();

  protected readonly severities = SEVERITIES;
  protected readonly codes = INCONSISTENCY_CODES;
  protected readonly today = localToday();
  protected readonly params = signal<FindingListParams>({
    from: null,
    to: null,
    userId: null,
    department: null,
    severity: null,
    code: null,
    includeDismissed: false,
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly employees = signal<Employee[]>([]);
  protected readonly departments = signal<string[]>([]);
  protected readonly result = signal<PagedFindings | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly dismissTarget = signal<Finding | null>(null);
  protected readonly restoreTarget = signal<Finding | null>(null);
  protected readonly dialogError = signal<string | null>(null);
  protected readonly saving = signal(false);

  protected readonly periodFrom = computed(() => this.params().from ?? this.result()?.dateFrom ?? '');
  protected readonly periodTo = computed(() => this.params().to ?? this.result()?.dateTo ?? '');
  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly groups = computed<FindingGroup[]>(() => {
    const groups: FindingGroup[] = [];
    for (const item of this.result()?.items ?? []) {
      const last = groups.at(-1);
      if (last && last.date === item.workDate) {
        last.items.push(item);
      } else {
        groups.push({ date: item.workDate, items: [item] });
      }
    }
    return groups;
  });
  protected readonly hasFilters = computed(() => {
    const params = this.params();
    return Boolean(
      params.from ||
        params.to ||
        params.userId ||
        params.department ||
        params.severity ||
        params.code ||
        params.includeDismissed,
    );
  });
  protected readonly selectedEmployeeMissing = computed(() => {
    const userId = this.params().userId;
    return userId !== null && !this.employees().some((employee) => employee.id === userId);
  });

  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(LOCALES[this.languageService.currentLanguage()], {
        weekday: 'long',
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
          this.inconsistencyService.list(params).pipe(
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

    this.reportService
      .filters()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (filters) => this.departments.set(filters.departments),
        error: () => this.departments.set([]),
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

  protected onDepartmentChange(event: Event): void {
    this.navigate({ department: (event.target as HTMLSelectElement).value || null, page: 1 });
  }

  protected onSeverityChange(event: Event): void {
    this.navigate({
      severity: parseOption((event.target as HTMLSelectElement).value, SEVERITIES),
      page: 1,
    });
  }

  protected onCodeChange(event: Event): void {
    this.navigate({
      code: parseOption((event.target as HTMLSelectElement).value, INCONSISTENCY_CODES),
      page: 1,
    });
  }

  protected onIncludeDismissedChange(event: Event): void {
    this.navigate({ includeDismissed: (event.target as HTMLInputElement).checked, page: 1 });
  }

  protected toggleSeverity(severity: Severity): void {
    this.navigate({ severity: this.params().severity === severity ? null : severity, page: 1 });
  }

  protected toggleCode(code: InconsistencyCode): void {
    this.navigate({ code: this.params().code === code ? null : code, page: 1 });
  }

  protected clearFilters(): void {
    this.navigate({
      from: null,
      to: null,
      userId: null,
      department: null,
      severity: null,
      code: null,
      includeDismissed: false,
      page: 1,
    });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected trackFinding(finding: Finding): string {
    return keyOf(finding);
  }

  protected describe(finding: Finding): string {
    const code = this.translate.instant(`inconsistencies.code.${finding.code}`) as string;
    return `${code} — ${finding.employeeName} — ${this.formatDate(finding.workDate)}`;
  }

  protected openDismiss(finding: Finding): void {
    this.actionError.set(null);
    this.dialogError.set(null);
    this.dismissTarget.set(finding);
  }

  protected openRestore(finding: Finding): void {
    this.actionError.set(null);
    this.restoreTarget.set(finding);
  }

  protected closeDialogs(): void {
    if (!this.saving()) {
      this.dismissTarget.set(null);
      this.restoreTarget.set(null);
      this.dialogError.set(null);
    }
  }

  protected confirmDismiss(note: string | null): void {
    const finding = this.dismissTarget();
    if (!finding || this.saving()) {
      return;
    }
    this.saving.set(true);
    this.dialogError.set(null);
    this.inconsistencyService
      .dismiss({ userId: finding.userId, workDate: finding.workDate, code: finding.code }, note)
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.dismissTarget.set(null);
          this.load();
        },
        error: (error: unknown) => {
          this.saving.set(false);
          this.dialogError.set(resolveHttpErrorMessage(error, this.translate));
        },
      });
  }

  protected confirmRestore(): void {
    const finding = this.restoreTarget();
    if (!finding || this.saving()) {
      return;
    }
    this.saving.set(true);
    this.inconsistencyService
      .restore({ userId: finding.userId, workDate: finding.workDate, code: finding.code })
      .subscribe({
        next: () => {
          this.saving.set(false);
          this.restoreTarget.set(null);
          this.load();
        },
        error: (error: unknown) => {
          this.saving.set(false);
          this.restoreTarget.set(null);
          this.actionError.set(resolveHttpErrorMessage(error, this.translate));
          this.load();
        },
      });
  }

  private applyQuery(query: ParamMap): void {
    const userId = query.get('userId');
    const params: FindingListParams = {
      from: parseDate(query.get('from')),
      to: parseDate(query.get('to')),
      userId: userId && UUID_PATTERN.test(userId) ? userId : null,
      department: query.get('department')?.trim() || null,
      severity: parseOption(query.get('severity'), SEVERITIES),
      code: parseOption(query.get('code'), INCONSISTENCY_CODES),
      includeDismissed: query.get('includeDismissed') === 'true',
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
    };
    this.params.set(params);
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

  private navigate(changes: Partial<FindingListParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }
}
