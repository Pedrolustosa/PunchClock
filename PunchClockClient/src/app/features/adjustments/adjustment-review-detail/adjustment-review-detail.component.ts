import { HttpErrorResponse } from '@angular/common/http';
import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, Params, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, startWith, switchMap } from 'rxjs';
import {
  AdjustmentDetail,
  AdjustmentStatus,
  DayPunch,
  PUNCH_TYPE_LABEL_KEYS,
} from '../../../core/models/adjustment.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { AdjustmentService } from '../adjustment.service';
import { describeAdjustment } from '../adjustment-text';

const MAX_NOTE_LENGTH = 300;
const MIN_REJECTION_NOTE_LENGTH = 3;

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

const LIST_QUERY_KEYS = ['status', 'search', 'page'] as const;

type Decision = 'approve' | 'reject';

type LoadResult = { detail: AdjustmentDetail } | { error: unknown };

interface PunchRow {
  type: DayPunch['type'];
  labelKey: string;
  time: string;
  affected: boolean;
}

@Component({
  selector: 'app-adjustment-review-detail',
  imports: [NgTemplateOutlet, ReactiveFormsModule, RouterLink, TranslatePipe, ConfirmDialogComponent],
  templateUrl: './adjustment-review-detail.component.html',
  styleUrl: './adjustment-review-detail.component.scss',
})
export class AdjustmentReviewDetailComponent {
  private readonly adjustmentService = inject(AdjustmentService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<string>();

  protected readonly maxNoteLength = MAX_NOTE_LENGTH;
  protected readonly noteControl = new FormControl('', {
    nonNullable: true,
    validators: [Validators.maxLength(MAX_NOTE_LENGTH)],
  });

  protected readonly detail = signal<AdjustmentDetail | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly noteError = signal(false);
  protected readonly confirmingApproval = signal(false);
  protected readonly deciding = signal<Decision | null>(null);

  private readonly adjustmentId = signal('');
  private readonly noteValue = toSignal(
    this.noteControl.valueChanges.pipe(startWith(this.noteControl.value)),
    { initialValue: '' },
  );

  protected readonly noteCount = computed(() => this.noteValue().length);
  protected readonly listQueryParams = signal<Params>({});
  protected readonly isOwn = computed(
    () => this.detail()?.employee.id === this.authService.currentUser()?.id,
  );
  protected readonly isPending = computed(() => this.detail()?.status === 'Pending');
  protected readonly canDecide = computed(() => this.isPending() && !this.isOwn());
  protected readonly beforeRows = computed(() => this.rows(this.detail()?.dayBefore, 'before'));
  protected readonly afterRows = computed(() => this.rows(this.detail()?.dayAfter, 'after'));

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        weekday: 'long',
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
    this.requests
      .pipe(
        switchMap((id) =>
          this.adjustmentService.getDetail(id).pipe(
            map((detail): LoadResult => ({ detail })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      const params: Params = {};
      for (const key of LIST_QUERY_KEYS) {
        const value = query.get(key);
        if (value) {
          params[key] = value;
        }
      }
      this.listQueryParams.set(params);
    });

    this.route.paramMap.pipe(takeUntilDestroyed()).subscribe((params) => {
      this.adjustmentId.set(params.get('id') ?? '');
      this.actionError.set(null);
      this.load();
    });

    this.noteControl.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      if (this.noteError() && this.noteControl.value.trim().length >= MIN_REJECTION_NOTE_LENGTH) {
        this.noteError.set(false);
      }
    });
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.adjustmentId());
  }

  protected statusClass(item: AdjustmentDetail): string {
    return STATUS_CLASSES[item.status];
  }

  protected dateLabel(date: string): string {
    return this.dateFormatter().format(new Date(date));
  }

  protected detailText(item: AdjustmentDetail): string {
    return describeAdjustment(item, this.translate, (value) => this.time(value));
  }

  protected requestedOn(item: AdjustmentDetail): string {
    return this.dateTimeFormatter().format(new Date(item.createdAt));
  }

  protected decidedBy(item: AdjustmentDetail): string | null {
    if (!item.decidedAt) {
      return null;
    }
    return this.translate.instant('approvals.decidedBy', {
      name: item.decidedByName ?? '—',
      date: this.dateTimeFormatter().format(new Date(item.decidedAt)),
    }) as string;
  }

  protected askApproval(): void {
    this.actionError.set(null);
    this.noteError.set(false);
    if (this.noteControl.invalid) {
      this.noteControl.markAsTouched();
      return;
    }
    this.confirmingApproval.set(true);
  }

  protected closeApproval(): void {
    if (!this.deciding()) {
      this.confirmingApproval.set(false);
    }
  }

  protected confirmApproval(): void {
    const item = this.detail();
    if (!item) {
      return;
    }
    this.deciding.set('approve');
    this.adjustmentService.approve(item.id, this.noteControl.value.trim()).subscribe({
      next: () => this.finish('approved'),
      error: (error: unknown) => this.fail(error),
    });
  }

  protected reject(): void {
    const item = this.detail();
    const note = this.noteControl.value.trim();
    this.actionError.set(null);
    if (!item || note.length < MIN_REJECTION_NOTE_LENGTH || this.noteControl.invalid) {
      this.noteError.set(true);
      return;
    }
    this.deciding.set('reject');
    this.adjustmentService.reject(item.id, note).subscribe({
      next: () => this.finish('rejected'),
      error: (error: unknown) => this.fail(error),
    });
  }

  private finish(notice: 'approved' | 'rejected'): void {
    this.deciding.set(null);
    this.confirmingApproval.set(false);
    void this.router.navigate(['/adjustments/review'], {
      queryParams: this.listQueryParams(),
      state: { approvalNotice: notice },
    });
  }

  private fail(error: unknown): void {
    this.deciding.set(null);
    this.confirmingApproval.set(false);
    this.actionError.set(resolveHttpErrorMessage(error, this.translate));
    if (error instanceof HttpErrorResponse && error.status === 400) {
      this.adjustmentService.refreshPendingCount();
      this.load();
    }
  }

  private rows(punches: DayPunch[] | null | undefined, side: 'before' | 'after'): PunchRow[] {
    const item = this.detail();
    if (!item || !punches) {
      return [];
    }
    const highlightBefore = item.kind !== 'Add';
    const highlightAfter = item.kind !== 'Remove';
    const highlight = side === 'before' ? highlightBefore : highlightAfter;
    return punches.map((punch) => ({
      type: punch.type,
      labelKey: PUNCH_TYPE_LABEL_KEYS[punch.type],
      time: this.time(punch.punchedAt),
      affected: highlight && punch.type === item.punchType,
    }));
  }

  private time(value: string | null): string {
    return value ? this.timeFormatter().format(new Date(value)) : '—';
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.detail.set(result.detail);
  }
}
