import { HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, computed, inject, input, output, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { Finding, FindingFacts } from '../../../core/models/inconsistency.model';
import { InconsistencyService } from '../../../core/services/inconsistency.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatDateTime } from '../../../core/utils/time-format';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { retryAfterMinutes } from '../../../core/utils/retry-after';
import { formatMinutes } from '../../../core/utils/minutes';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const SEVERITY_CLASSES: Record<string, string> = {
  High: 'border-red-200 bg-red-50 text-red-700',
  Medium: 'border-amber-200 bg-amber-50 text-amber-800',
  Low: 'border-sky-200 bg-sky-50 text-sky-800',
};

function minutes(facts: FindingFacts, key: string): string {
  const value = Number(facts[key]);
  return Number.isFinite(value) ? formatMinutes(value) : '';
}

function text(facts: FindingFacts, key: string): string {
  const value = facts[key];
  return value === undefined || value === null ? '' : String(value);
}

@Component({
  selector: 'app-finding-row',
  imports: [RouterLink, TranslatePipe],
  templateUrl: './finding-row.component.html',
  styleUrl: './finding-row.component.scss',
})
export class FindingRowComponent {
  readonly finding = input.required<Finding>();
  readonly explainerEnabled = input(false);
  readonly busy = input(false);

  readonly dismiss = output<Finding>();
  readonly restore = output<Finding>();

  private readonly inconsistencyService = inject(InconsistencyService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private explainRequest: Subscription | null = null;

  protected readonly explainOpen = signal(false);
  protected readonly explaining = signal(false);
  protected readonly explanation = signal<string | null>(null);
  protected readonly explainError = signal<string | null>(null);

  protected readonly severityClass = computed(
    () => SEVERITY_CLASSES[this.finding().severity] ?? SEVERITY_CLASSES['Low'],
  );
  protected readonly descriptionKey = computed(() => `inconsistencies.desc.${this.finding().code}`);
  protected readonly descriptionParams = computed(() => {
    this.languageService.currentLanguage();
    const facts = this.finding().facts ?? {};
    const kind = text(facts, 'absenceKind');
    return {
      days: text(facts, 'days'),
      times: text(facts, 'times'),
      entry: text(facts, 'entry'),
      median: text(facts, 'median'),
      diff: minutes(facts, 'diffMinutes'),
      actual: minutes(facts, 'actualMinutes'),
      expected: minutes(facts, 'expectedMinutes'),
      worked: minutes(facts, 'workedMinutes'),
      first: text(facts, 'first'),
      second: text(facts, 'second'),
      seconds: text(facts, 'seconds'),
      absenceKind: kind ? this.optional(`absences.kind.${kind}`) ?? kind : '',
    };
  });
  protected readonly timesheetQuery = computed(() => ({
    userId: this.finding().userId,
    month: this.finding().workDate.slice(0, 7),
  }));
  protected readonly dismissedAt = computed(() => {
    const value = this.finding().dismissedAt;
    if (!value) {
      return '';
    }
    return formatDateTime(
      value,
      LOCALES[this.languageService.currentLanguage()],
      this.workTimeZone.timeZone(),
    );
  });

  constructor() {
    inject(DestroyRef).onDestroy(() => this.explainRequest?.unsubscribe());
  }

  protected explain(): void {
    if (this.explaining()) {
      return;
    }
    const finding = this.finding();
    this.explainOpen.set(true);
    this.explaining.set(true);
    this.explanation.set(null);
    this.explainError.set(null);
    this.explainRequest?.unsubscribe();
    this.explainRequest = this.inconsistencyService
      .explain({ userId: finding.userId, workDate: finding.workDate, code: finding.code })
      .subscribe({
        next: (result) => {
          this.explaining.set(false);
          this.explanation.set(result.text);
        },
        error: (error: unknown) => {
          this.explaining.set(false);
          this.explainError.set(this.explainFailure(error));
        },
      });
  }

  private explainFailure(error: unknown): string {
    const minutes =
      error instanceof HttpErrorResponse && error.status === 429
        ? retryAfterMinutes(error.headers)
        : null;
    if (minutes !== null) {
      return this.translate.instant('inconsistencies.explainLimit', { minutes }) as string;
    }
    if (error instanceof HttpErrorResponse && error.status === 503) {
      return this.translate.instant('inconsistencies.explainError') as string;
    }
    return resolveHttpErrorMessage(error, this.translate);
  }

  protected closeExplanation(): void {
    this.explainRequest?.unsubscribe();
    this.explaining.set(false);
    this.explainOpen.set(false);
    this.explanation.set(null);
    this.explainError.set(null);
  }

  private optional(key: string): string | null {
    const value = this.translate.instant(key) as unknown;
    return typeof value === 'string' && value !== key ? value : null;
  }
}
