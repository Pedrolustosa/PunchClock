import { COMPANY_ROLES, hasAnyRole } from '../../../core/models/user.model';
import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  HOLIDAY_KIND_CLASSES,
  Holiday,
  HolidaysResponse,
  MAX_HOLIDAY_YEAR,
  MIN_HOLIDAY_YEAR,
} from '../../../core/models/holiday.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { HolidayFormComponent } from '../holiday-form/holiday-form.component';
import { HolidayService } from '../holiday.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const WEEKEND = new Set(['Saturday', 'Sunday']);

type LoadResult = { response: HolidaysResponse } | { error: unknown };

interface Notice {
  key: string;
  params?: Record<string, unknown>;
}

function currentYear(): number {
  return new Date().getFullYear();
}

function parseYear(value: string | null): number {
  const year = Number(value);
  return Number.isInteger(year) && year >= MIN_HOLIDAY_YEAR && year <= MAX_HOLIDAY_YEAR
    ? year
    : currentYear();
}

@Component({
  selector: 'app-holiday-list',
  imports: [ConfirmDialogComponent, HolidayFormComponent, NgTemplateOutlet, TranslatePipe],
  templateUrl: './holiday-list.component.html',
  styleUrl: './holiday-list.component.scss',
})
export class HolidayListComponent {
  private readonly holidayService = inject(HolidayService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<number>();

  protected readonly minYear = MIN_HOLIDAY_YEAR;
  protected readonly maxYear = MAX_HOLIDAY_YEAR;
  protected readonly isHrStaff = computed(() =>
    hasAnyRole(this.authService.currentUser(), COMPANY_ROLES),
  );
  protected readonly year = signal(currentYear());
  protected readonly result = signal<HolidaysResponse | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly notice = signal<Notice | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly showForm = signal(false);
  protected readonly confirmImport = signal(false);
  protected readonly importing = signal(false);
  protected readonly pendingRemoval = signal<Holiday | null>(null);
  protected readonly removingId = signal<string | null>(null);

  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(LOCALES[this.languageService.currentLanguage()], {
        day: '2-digit',
        month: '2-digit',
        timeZone: 'UTC',
      }),
  );

  constructor() {
    this.requests
      .pipe(
        switchMap((year) =>
          this.holidayService.list(year).pipe(
            map((response): LoadResult => ({ response })),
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
    this.requests.next(this.year());
  }

  protected goToYear(year: number): void {
    if (Number.isInteger(year) && year >= MIN_HOLIDAY_YEAR && year <= MAX_HOLIDAY_YEAR) {
      this.showForm.set(false);
      void this.router.navigate([], {
        relativeTo: this.route,
        queryParams: { year: year === currentYear() ? null : year },
      });
    }
  }

  protected onYearInput(event: Event): void {
    const input = event.target as HTMLInputElement;
    const year = Number(input.value);
    if (Number.isInteger(year) && year >= MIN_HOLIDAY_YEAR && year <= MAX_HOLIDAY_YEAR) {
      this.goToYear(year);
    } else {
      input.value = String(this.year());
    }
  }

  protected dateLabel(holiday: Holiday): string {
    return this.dateFormatter().format(new Date(holiday.date));
  }

  protected isWeekend(holiday: Holiday): boolean {
    return WEEKEND.has(holiday.weekday);
  }

  protected kindClass(holiday: Holiday): string {
    return HOLIDAY_KIND_CLASSES[holiday.kind];
  }

  protected openForm(): void {
    this.notice.set(null);
    this.actionError.set(null);
    this.showForm.set(true);
  }

  protected onSaved(): void {
    this.showForm.set(false);
    this.notice.set({ key: 'holidays.form.saved' });
    this.load();
  }

  protected askImport(): void {
    this.notice.set(null);
    this.actionError.set(null);
    this.confirmImport.set(true);
  }

  protected closeImport(): void {
    if (!this.importing()) {
      this.confirmImport.set(false);
    }
  }

  protected runImport(): void {
    this.importing.set(true);
    this.holidayService.importNational(this.year()).subscribe({
      next: (result) => {
        this.importing.set(false);
        this.confirmImport.set(false);
        this.notice.set({
          key: 'holidays.imported',
          params: { created: result.created, skipped: result.skipped },
        });
        this.load();
      },
      error: (error: unknown) => {
        this.importing.set(false);
        this.confirmImport.set(false);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected askRemoval(holiday: Holiday): void {
    this.notice.set(null);
    this.actionError.set(null);
    this.pendingRemoval.set(holiday);
  }

  protected closeRemoval(): void {
    if (!this.removingId()) {
      this.pendingRemoval.set(null);
    }
  }

  protected confirmRemoval(): void {
    const holiday = this.pendingRemoval();
    if (!holiday) {
      return;
    }
    this.removingId.set(holiday.id);
    this.holidayService.remove(holiday.id).subscribe({
      next: () => {
        this.removingId.set(null);
        this.pendingRemoval.set(null);
        this.notice.set({ key: 'holidays.removed' });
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
    this.year.set(parseYear(query.get('year')));
    this.load();
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.result.set(result.response);
  }
}
