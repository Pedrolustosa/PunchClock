import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, debounceTime, distinctUntilChanged, map, of, switchMap } from 'rxjs';
import {
  ADJUSTMENT_STATUSES,
  AdminAdjustment,
  AdminAdjustmentListParams,
  AdjustmentStatus,
  PagedAdminAdjustments,
  ReviewStatusFilter,
} from '../../../core/models/adjustment.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { AdjustmentService } from '../adjustment.service';
import { describeAdjustment } from '../adjustment-text';

const PAGE_SIZE = 10;

const DEFAULT_STATUS: ReviewStatusFilter = 'Pending';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const STATUS_CLASSES: Record<AdjustmentStatus, string> = {
  Pending: 'bg-amber-50 text-amber-800 ring-amber-300',
  Approved: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  Rejected: 'bg-red-50 text-red-700 ring-red-300',
  Cancelled: 'bg-slate-100 text-slate-600 ring-slate-300',
};

const REASON_PREVIEW_LENGTH = 80;

type Notice = 'approved' | 'rejected';

const NOTICE_KEYS: Record<Notice, string> = {
  approved: 'approvals.approved',
  rejected: 'approvals.rejected',
};

type LoadResult = { page: PagedAdminAdjustments } | { error: unknown };

function parseStatus(value: string | null): ReviewStatusFilter {
  if (value === 'all') {
    return 'all';
  }
  return ADJUSTMENT_STATUSES.includes(value as AdjustmentStatus)
    ? (value as AdjustmentStatus)
    : DEFAULT_STATUS;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function takeNotice(): Notice | null {
  const state = (window.history.state ?? {}) as { approvalNotice?: Notice };
  const notice = state.approvalNotice;
  if (!notice) {
    return null;
  }
  window.history.replaceState({ ...state, approvalNotice: null }, '');
  return notice in NOTICE_KEYS ? notice : null;
}

export function toReviewQueryParams(
  params: Pick<AdminAdjustmentListParams, 'status' | 'search' | 'page'>,
): Record<string, string | number | null> {
  return {
    status: params.status === DEFAULT_STATUS ? null : params.status,
    search: params.search || null,
    page: params.page === 1 ? null : params.page,
  };
}

@Component({
  selector: 'app-adjustment-review-list',
  imports: [NgTemplateOutlet, ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './adjustment-review-list.component.html',
  styleUrl: './adjustment-review-list.component.scss',
})
export class AdjustmentReviewListComponent {
  private readonly adjustmentService = inject(AdjustmentService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<AdminAdjustmentListParams>();

  protected readonly statuses = ADJUSTMENT_STATUSES;
  protected readonly searchControl = new FormControl('', { nonNullable: true });
  protected readonly params = signal<AdminAdjustmentListParams>({
    status: DEFAULT_STATUS,
    search: '',
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly result = signal<PagedAdminAdjustments | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);

  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly listQueryParams = computed(() => toReviewQueryParams(this.params()));
  protected readonly emptyKey = computed(() =>
    this.params().status === 'Pending' && !this.params().search
      ? 'approvals.emptyPending'
      : 'approvals.empty',
  );

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );
  private readonly timeFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { hour: '2-digit', minute: '2-digit' }),
  );
  private readonly dateTimeFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { dateStyle: 'short', timeStyle: 'short' }),
  );

  constructor() {
    const notice = takeNotice();
    if (notice) {
      this.notice.set(NOTICE_KEYS[notice]);
    }

    this.requests
      .pipe(
        switchMap((params) =>
          this.adjustmentService.listAll(params).pipe(
            map((page): LoadResult => ({ page })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));

    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed())
      .subscribe((search) => {
        if (search.trim() !== this.params().search) {
          this.navigate({ search: search.trim(), page: 1 });
        }
      });
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected onStatusChange(event: Event): void {
    const status = parseStatus((event.target as HTMLSelectElement).value);
    this.navigate({ status, page: 1 });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected statusClass(item: AdminAdjustment): string {
    return STATUS_CLASSES[item.status];
  }

  protected dateLabel(date: string): string {
    return this.dateFormatter().format(new Date(date));
  }

  protected requestedOn(item: AdminAdjustment): string {
    return this.dateTimeFormatter().format(new Date(item.createdAt));
  }

  protected detail(item: AdminAdjustment): string {
    return describeAdjustment(item, this.translate, (value) =>
      value ? this.timeFormatter().format(new Date(value)) : '—',
    );
  }

  protected shortReason(item: AdminAdjustment): string {
    return item.reason.length > REASON_PREVIEW_LENGTH
      ? `${item.reason.slice(0, REASON_PREVIEW_LENGTH).trimEnd()}…`
      : item.reason;
  }

  private applyQuery(query: ParamMap): void {
    const params: AdminAdjustmentListParams = {
      status: parseStatus(query.get('status')),
      search: (query.get('search') ?? '').trim(),
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
    };
    this.params.set(params);
    if (this.searchControl.value.trim() !== params.search) {
      this.searchControl.setValue(params.search, { emitEvent: false });
    }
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

  private navigate(changes: Partial<AdminAdjustmentListParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toReviewQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }
}
