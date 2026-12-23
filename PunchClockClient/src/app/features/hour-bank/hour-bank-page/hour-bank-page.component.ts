import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable, Subject, catchError, map, of, switchMap } from 'rxjs';
import { HourBank, MonthBalance } from '../../../core/models/hour-bank.model';
import { AuthService } from '../../../core/services/auth.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { formatSignedDuration } from '../../../core/utils/duration';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes } from '../../../core/utils/minutes';
import { ScheduleService } from '../../schedules/schedule.service';
import { EntryFormComponent } from '../entry-form/entry-form.component';
import { HourBankService } from '../hour-bank.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

interface EmployeeOption {
  id: string;
  label: string;
}

type LoadResult = { bank: HourBank } | { error: unknown };

@Component({
  selector: 'app-hour-bank-page',
  imports: [RouterLink, TranslatePipe, EntryFormComponent],
  templateUrl: './hour-bank-page.component.html',
  styleUrl: './hour-bank-page.component.scss',
})
export class HourBankPageComponent {
  private readonly hourBankService = inject(HourBankService);
  private readonly scheduleService = inject(ScheduleService);
  private readonly authService = inject(AuthService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<string | null>();

  protected readonly bank = signal<HourBank | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly requestedUserId = signal<string | null>(null);
  protected readonly employees = signal<EmployeeOption[]>([]);
  protected readonly formOpen = signal(false);
  protected readonly savedMessage = signal(false);

  protected readonly currentUserId = computed(() => this.authService.currentUser()?.id ?? '');
  protected readonly isAdmin = computed(
    () => this.authService.currentUser()?.roles.includes('Admin') ?? false,
  );
  protected readonly selectedUserId = computed(
    () => this.requestedUserId() ?? this.currentUserId(),
  );

  protected readonly employeeOptions = computed<EmployeeOption[]>(() => {
    const options = this.employees();
    const bank = this.bank();
    if (!bank || options.some((option) => option.id === bank.userId)) {
      return options;
    }
    return [...options, { id: bank.userId, label: bank.fullName }];
  });

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly monthFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }),
  );
  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );

  protected readonly monthsNewestFirst = computed(() => [...(this.bank()?.months ?? [])].reverse());
  protected readonly isEmpty = computed(() => (this.bank()?.months.length ?? 0) === 0);
  protected readonly balance = computed(() => formatSignedDuration(this.bank()?.balanceSeconds ?? 0));
  protected readonly calculated = computed(() =>
    formatSignedDuration(this.bank()?.calculatedSeconds ?? 0),
  );
  protected readonly adjustments = computed(() =>
    formatSignedDuration(this.bank()?.adjustmentsSeconds ?? 0),
  );
  protected readonly sinceLabel = computed(() => {
    const since = this.bank()?.since;
    return since ? this.monthLabel(since) : null;
  });

  constructor() {
    this.requests
      .pipe(
        switchMap((userId) =>
          this.load(userId).pipe(
            map((bank): LoadResult => ({ bank })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      this.requestedUserId.set(this.isAdmin() ? query.get('userId') || null : null);
      this.formOpen.set(false);
      this.savedMessage.set(false);
      this.reload();
    });

    if (this.isAdmin()) {
      this.scheduleService
        .loadAll()
        .pipe(takeUntilDestroyed())
        .subscribe({
          next: (items) =>
            this.employees.set(
              items.map(({ user }) => ({ id: user.id, label: `${user.fullName} — ${user.email}` })),
            ),
          error: () => this.employees.set([]),
        });
    }
  }

  protected reload(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.requestedUserId());
  }

  protected onEmployeeChange(event: Event): void {
    const userId = (event.target as HTMLSelectElement).value;
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: { userId: userId === this.currentUserId() ? null : userId },
    });
  }

  protected openForm(): void {
    this.savedMessage.set(false);
    this.formOpen.set(true);
  }

  protected closeForm(): void {
    this.formOpen.set(false);
  }

  protected onSaved(): void {
    this.formOpen.set(false);
    this.savedMessage.set(true);
    this.reload();
  }

  protected monthLabel(month: string): string {
    if (!MONTH_PATTERN.test(month)) {
      return month;
    }
    const [year, monthNumber] = month.split('-').map(Number);
    return this.monthFormatter().format(new Date(Date.UTC(year, monthNumber - 1, 1)));
  }

  protected dateLabel(date: string): string {
    return this.dateFormatter().format(new Date(date));
  }

  protected signed(seconds: number): string {
    return formatSignedDuration(seconds);
  }

  protected amount(minutes: number): string {
    return formatMinutes(minutes);
  }

  protected timesheetParams(bank: HourBank, month: MonthBalance): Record<string, string | null> {
    return {
      month: month.month,
      userId: this.isAdmin() && bank.userId !== this.currentUserId() ? bank.userId : null,
    };
  }

  protected toneClass(seconds: number): string {
    if (Math.abs(seconds) < 60) {
      return 'text-slate-900';
    }
    return seconds > 0 ? 'text-emerald-700' : 'text-red-700';
  }

  protected balanceCardClass(seconds: number): string {
    if (Math.abs(seconds) < 60) {
      return 'balance-neutral';
    }
    return seconds > 0 ? 'balance-positive' : 'balance-negative';
  }

  private load(userId: string | null): Observable<HourBank> {
    return userId && userId !== this.currentUserId()
      ? this.hourBankService.loadEmployee(userId)
      : this.hourBankService.loadMine();
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.bank.set(null);
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.bank.set(result.bank);
  }
}
