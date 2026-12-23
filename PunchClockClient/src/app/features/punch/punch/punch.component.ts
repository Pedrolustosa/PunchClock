import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { finalize, interval } from 'rxjs';
import { PUNCH_TYPES, Punch, PunchType, TodayPunches } from '../../../core/models/punch.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { PunchService } from '../punch.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

@Component({
  selector: 'app-punch',
  imports: [TranslatePipe],
  templateUrl: './punch.component.html',
  styleUrl: './punch.component.scss',
})
export class PunchComponent implements OnInit {
  private readonly punchService = inject(PunchService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);

  protected readonly punchTypes = PUNCH_TYPES;
  protected readonly now = signal(new Date());
  protected readonly today = signal<TodayPunches | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly registering = signal(false);
  protected readonly registered = signal<Punch | null>(null);
  protected readonly registerError = signal<string | null>(null);

  protected readonly dayComplete = computed(() => this.today()?.allowedTypes.length === 0);

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        weekday: 'long',
        day: 'numeric',
        month: 'long',
        year: 'numeric',
      }),
  );

  private readonly timeFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        hour: '2-digit',
        minute: '2-digit',
        second: '2-digit',
      }),
  );

  protected readonly currentDate = computed(() => this.dateFormatter().format(this.now()));
  protected readonly currentTime = computed(() => this.timeFormatter().format(this.now()));

  constructor() {
    interval(1000)
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.now.set(new Date()));
  }

  ngOnInit(): void {
    this.loadToday();
  }

  protected loadToday(): void {
    this.loading.set(true);
    this.loadError.set(null);

    this.punchService.loadToday().subscribe({
      next: (today) => {
        this.today.set(today);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected isAllowed(type: PunchType): boolean {
    return this.today()?.allowedTypes.includes(type) ?? false;
  }

  protected formatTime(value: string): string {
    return this.timeFormatter().format(new Date(value));
  }

  protected register(type: PunchType): void {
    if (this.registering() || !this.isAllowed(type)) {
      return;
    }

    this.registering.set(true);
    this.registered.set(null);
    this.registerError.set(null);

    this.punchService.register(type).subscribe({
      next: (punch) => {
        this.registered.set(punch);
        this.refreshToday();
      },
      error: (error: unknown) => {
        this.registerError.set(resolveHttpErrorMessage(error, this.translate));
        if (error instanceof HttpErrorResponse && error.status === 400) {
          this.refreshToday();
          return;
        }
        this.registering.set(false);
      },
    });
  }

  private refreshToday(): void {
    this.punchService
      .loadToday()
      .pipe(finalize(() => this.registering.set(false)))
      .subscribe({
        next: (today) => this.today.set(today),
        error: (error: unknown) =>
          this.registerError.set(resolveHttpErrorMessage(error, this.translate)),
      });
  }
}
