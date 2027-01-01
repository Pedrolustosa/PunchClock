import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { Closure } from '../../../core/models/closure.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatDateTime } from '../../../core/utils/time-format';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ClosureService } from '../closure.service';
import { completedMonths, monthDate } from '../closure-months';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const RECENT_MONTHS = 12;

type LoadResult = { items: Closure[] } | { error: unknown };

interface MonthRow {
  month: string;
  closure: Closure | null;
}

@Component({
  selector: 'app-closure-list',
  imports: [RouterLink, TranslatePipe],
  templateUrl: './closure-list.component.html',
  styleUrl: './closure-list.component.scss',
})
export class ClosureListComponent {
  private readonly closureService = inject(ClosureService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly requests = new Subject<void>();

  protected readonly closures = signal<Closure[] | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly monthFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }),
  );

  protected readonly rows = computed<MonthRow[]>(() => {
    const closures = this.closures() ?? [];
    const byMonth = new Map(closures.map((closure) => [closure.month, closure]));
    const months = new Set([...completedMonths(RECENT_MONTHS), ...byMonth.keys()]);
    return [...months]
      .sort((first, second) => second.localeCompare(first))
      .map((month) => ({ month, closure: byMonth.get(month) ?? null }));
  });

  constructor() {
    this.requests
      .pipe(
        switchMap(() =>
          this.closureService.list().pipe(
            map((response): LoadResult => ({ items: response.items })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next();
  }

  protected monthLabel(month: string): string {
    return this.monthFormatter().format(monthDate(month));
  }

  protected closedAtLabel(closure: Closure): string {
    return formatDateTime(closure.closedAt, this.locale(), this.workTimeZone.timeZone());
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.closures.set(result.items);
  }
}
