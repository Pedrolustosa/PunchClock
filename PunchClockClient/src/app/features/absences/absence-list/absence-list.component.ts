import { COMPANY_ROLES, hasAnyRole } from '../../../core/models/user.model';
import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, debounceTime, distinctUntilChanged, map, of, switchMap } from 'rxjs';
import {
  ABSENCE_KINDS,
  ABSENCE_KIND_CLASSES,
  Absence,
  AbsenceKind,
  AbsenceListParams,
  PagedAbsences,
} from '../../../core/models/absence.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { AbsenceService } from '../absence.service';

const PAGE_SIZE = 10;

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type Notice = 'created';

type LoadResult = { page: PagedAbsences } | { error: unknown };

function parseKind(value: string | null): AbsenceKind | null {
  return ABSENCE_KINDS.includes(value as AbsenceKind) ? (value as AbsenceKind) : null;
}

function parseDate(value: string | null): string | null {
  return value && DATE_PATTERN.test(value) ? value : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function takeNotice(): Notice | null {
  const state = (window.history.state ?? {}) as { absenceNotice?: Notice };
  const notice = state.absenceNotice;
  if (!notice) {
    return null;
  }
  window.history.replaceState({ ...state, absenceNotice: null }, '');
  return notice === 'created' ? notice : null;
}

function toQueryParams(params: AbsenceListParams): Record<string, string | number | null> {
  return {
    kind: params.kind,
    from: params.dateFrom,
    to: params.dateTo,
    search: params.search || null,
    page: params.page === 1 ? null : params.page,
  };
}

@Component({
  selector: 'app-absence-list',
  imports: [
    ConfirmDialogComponent,
    NgTemplateOutlet,
    ReactiveFormsModule,
    RouterLink,
    TranslatePipe,
  ],
  templateUrl: './absence-list.component.html',
  styleUrl: './absence-list.component.scss',
})
export class AbsenceListComponent {
  private readonly absenceService = inject(AbsenceService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<AbsenceListParams>();

  protected readonly kinds = ABSENCE_KINDS;
  protected readonly searchControl = new FormControl('', { nonNullable: true });
  protected readonly isHrStaff = computed(() =>
    hasAnyRole(this.authService.currentUser(), COMPANY_ROLES),
  );
  protected readonly params = signal<AbsenceListParams>({
    kind: null,
    dateFrom: null,
    dateTo: null,
    search: '',
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly result = signal<PagedAbsences | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly pendingRemoval = signal<Absence | null>(null);
  protected readonly removingId = signal<string | null>(null);

  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly shortFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), { day: '2-digit', month: '2-digit', timeZone: 'UTC' }),
  );
  private readonly fullFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );

  constructor() {
    if (takeNotice()) {
      this.notice.set('absences.form.saved');
    }

    this.requests
      .pipe(
        switchMap((params) =>
          (this.isHrStaff()
            ? this.absenceService.listAll(params)
            : this.absenceService.listMine(params)
          ).pipe(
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

  protected onKindChange(event: Event): void {
    this.navigate({ kind: parseKind((event.target as HTMLSelectElement).value), page: 1 });
  }

  protected onFromChange(event: Event): void {
    this.navigate({ dateFrom: parseDate((event.target as HTMLInputElement).value), page: 1 });
  }

  protected onToChange(event: Event): void {
    this.navigate({ dateTo: parseDate((event.target as HTMLInputElement).value), page: 1 });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected kindClass(item: Absence): string {
    return ABSENCE_KIND_CLASSES[item.kind];
  }

  protected periodLabel(item: Absence): string {
    const start = this.shortFormatter().format(new Date(item.startDate));
    if (item.startDate === item.endDate) {
      return start;
    }
    return this.translate.instant('absences.period', {
      start,
      end: this.shortFormatter().format(new Date(item.endDate)),
    }) as string;
  }

  protected periodTitle(item: Absence): string {
    const start = this.fullFormatter().format(new Date(item.startDate));
    if (item.startDate === item.endDate) {
      return start;
    }
    return this.translate.instant('absences.period', {
      start,
      end: this.fullFormatter().format(new Date(item.endDate)),
    }) as string;
  }

  protected askRemoval(item: Absence): void {
    this.actionError.set(null);
    this.notice.set(null);
    this.pendingRemoval.set(item);
  }

  protected closeRemoval(): void {
    if (!this.removingId()) {
      this.pendingRemoval.set(null);
    }
  }

  protected confirmRemoval(): void {
    const item = this.pendingRemoval();
    if (!item) {
      return;
    }
    this.removingId.set(item.id);
    this.absenceService.remove(item.id).subscribe({
      next: () => {
        this.removingId.set(null);
        this.pendingRemoval.set(null);
        this.notice.set('absences.removed');
        this.load();
      },
      error: (error: unknown) => {
        this.removingId.set(null);
        this.pendingRemoval.set(null);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private applyQuery(query: ParamMap): void {
    const params: AbsenceListParams = {
      kind: parseKind(query.get('kind')),
      dateFrom: parseDate(query.get('from')),
      dateTo: parseDate(query.get('to')),
      search: this.isHrStaff() ? (query.get('search') ?? '').trim() : '',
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

  private navigate(changes: Partial<AbsenceListParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }
}
