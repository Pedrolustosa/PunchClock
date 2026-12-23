import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  ADJUSTMENT_STATUSES,
  Adjustment,
  AdjustmentListParams,
  AdjustmentStatus,
  PUNCH_TYPE_LABEL_KEYS,
  PagedAdjustments,
} from '../../../core/models/adjustment.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { AdjustmentService } from '../adjustment.service';

const PAGE_SIZE = 10;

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

type Notice = 'created' | 'cancelled';

const NOTICE_KEYS: Record<Notice, string> = {
  created: 'adjustments.form.created',
  cancelled: 'adjustments.cancelled',
};

type LoadResult = { page: PagedAdjustments } | { error: unknown };

function parseStatus(value: string | null): AdjustmentStatus | null {
  return ADJUSTMENT_STATUSES.includes(value as AdjustmentStatus)
    ? (value as AdjustmentStatus)
    : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function takeNotice(): Notice | null {
  const state = (window.history.state ?? {}) as { adjustmentNotice?: Notice };
  const notice = state.adjustmentNotice;
  if (!notice) {
    return null;
  }
  window.history.replaceState({ ...state, adjustmentNotice: null }, '');
  return notice in NOTICE_KEYS ? notice : null;
}

@Component({
  selector: 'app-adjustment-list',
  imports: [NgTemplateOutlet, RouterLink, TranslatePipe, ConfirmDialogComponent],
  templateUrl: './adjustment-list.component.html',
  styleUrl: './adjustment-list.component.scss',
})
export class AdjustmentListComponent {
  private readonly adjustmentService = inject(AdjustmentService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<AdjustmentListParams>();

  protected readonly statuses = ADJUSTMENT_STATUSES;
  protected readonly params = signal<AdjustmentListParams>({
    status: null,
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly result = signal<PagedAdjustments | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly pendingCancel = signal<Adjustment | null>(null);
  protected readonly cancellingId = signal<string | null>(null);

  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));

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
          this.adjustmentService.list(params).pipe(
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

  protected statusClass(item: Adjustment): string {
    return STATUS_CLASSES[item.status];
  }

  protected dateLabel(date: string): string {
    return this.dateFormatter().format(new Date(date));
  }

  protected requestedOn(item: Adjustment): string {
    return this.dateTimeFormatter().format(new Date(item.createdAt));
  }

  protected detail(item: Adjustment): string {
    const type = item.punchType
      ? (this.translate.instant(PUNCH_TYPE_LABEL_KEYS[item.punchType]) as string)
      : '—';
    const current = this.time(item.currentPunchedAt);
    const requested = this.time(item.requestedAt);
    switch (item.kind) {
      case 'Add':
        return this.translate.instant('adjustments.detail.add', { type, time: requested }) as string;
      case 'Change':
        return this.translate.instant('adjustments.detail.change', {
          type,
          from: current,
          to: requested,
        }) as string;
      default:
        return this.translate.instant('adjustments.detail.remove', { type, time: current }) as string;
    }
  }

  protected askCancel(item: Adjustment): void {
    this.actionError.set(null);
    this.notice.set(null);
    this.pendingCancel.set(item);
  }

  protected closeCancel(): void {
    if (!this.cancellingId()) {
      this.pendingCancel.set(null);
    }
  }

  protected confirmCancel(): void {
    const item = this.pendingCancel();
    if (!item) {
      return;
    }
    this.cancellingId.set(item.id);
    this.adjustmentService.cancel(item.id).subscribe({
      next: () => {
        this.cancellingId.set(null);
        this.pendingCancel.set(null);
        this.notice.set(NOTICE_KEYS.cancelled);
        this.load();
      },
      error: (error: unknown) => {
        this.cancellingId.set(null);
        this.pendingCancel.set(null);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private time(value: string | null): string {
    return value ? this.timeFormatter().format(new Date(value)) : '—';
  }

  private applyQuery(query: ParamMap): void {
    this.params.set({
      status: parseStatus(query.get('status')),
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

  private navigate(changes: Partial<AdjustmentListParams>): void {
    const next = { ...this.params(), ...changes };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { status: next.status, page: next.page === 1 ? null : next.page },
      replaceUrl: true,
    });
  }
}
