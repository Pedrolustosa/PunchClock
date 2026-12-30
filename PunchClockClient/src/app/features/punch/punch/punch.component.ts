import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { finalize, interval } from 'rxjs';
import {
  DevicePosition,
  GeolocationMode,
  GeolocationSettings,
} from '../../../core/models/geolocation.model';
import { PUNCH_TYPES, Punch, PunchType, TodayPunches } from '../../../core/models/punch.model';
import { DeviceLocationService } from '../../../core/services/device-location.service';
import { GeolocationApiService } from '../../../core/services/geolocation-api.service';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { locationErrorCodeOf } from '../../../core/utils/location-error';
import { LocationNoticeDialogComponent } from '../../../shared/location-notice-dialog/location-notice-dialog.component';
import { LocationStatusBadgeComponent } from '../../../shared/location-status-badge/location-status-badge.component';
import { PunchService } from '../punch.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

@Component({
  selector: 'app-punch',
  imports: [LocationNoticeDialogComponent, LocationStatusBadgeComponent, TranslatePipe],
  templateUrl: './punch.component.html',
  styleUrl: './punch.component.scss',
})
export class PunchComponent implements OnInit {
  private readonly punchService = inject(PunchService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly geolocationApi = inject(GeolocationApiService);
  private readonly deviceLocation = inject(DeviceLocationService);

  protected readonly punchTypes = PUNCH_TYPES;
  protected readonly now = signal(new Date());
  protected readonly today = signal<TodayPunches | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly registering = signal(false);
  protected readonly registered = signal<Punch | null>(null);
  protected readonly registerError = signal<string | null>(null);
  protected readonly locationNotice = signal<string | null>(null);
  protected readonly settings = signal<GeolocationSettings | null>(null);
  protected readonly noticeType = signal<PunchType | null>(null);
  protected readonly noticeBusy = signal(false);
  protected readonly noticeError = signal<string | null>(null);
  protected readonly locatingType = signal<PunchType | null>(null);

  protected readonly mode = computed<GeolocationMode>(() => this.settings()?.mode ?? 'Off');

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
    this.geolocationApi.getSettings().subscribe({
      next: (settings) => this.settings.set(settings),
      error: () => this.settings.set(null),
    });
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

    this.registered.set(null);
    this.registerError.set(null);
    this.locationNotice.set(null);

    const settings = this.settings();
    if (!settings || settings.mode === 'Off') {
      this.submit(type, null);
      return;
    }
    if (!settings.acknowledged) {
      this.noticeError.set(null);
      this.noticeType.set(type);
      return;
    }
    void this.locateAndSubmit(type);
  }

  protected acceptNotice(): void {
    const type = this.noticeType();
    if (!type || this.noticeBusy()) {
      return;
    }
    this.noticeBusy.set(true);
    this.noticeError.set(null);
    this.geolocationApi.acknowledge().subscribe({
      next: () => {
        this.noticeBusy.set(false);
        this.noticeType.set(null);
        this.settings.update((settings) => (settings ? { ...settings, acknowledged: true } : settings));
        void this.locateAndSubmit(type);
      },
      error: (error: unknown) => {
        this.noticeBusy.set(false);
        this.noticeError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected cancelNotice(): void {
    const type = this.noticeType();
    if (!type || this.noticeBusy()) {
      return;
    }
    this.noticeType.set(null);
    if (this.mode() === 'Enforce') {
      this.registerError.set(this.translate.instant('geolocation.error.LocationRequired') as string);
      return;
    }
    this.locationNotice.set(this.translate.instant('geolocation.skipped') as string);
    this.submit(type, null);
  }

  private async locateAndSubmit(type: PunchType): Promise<void> {
    this.registering.set(true);
    this.locatingType.set(type);
    const result = await this.deviceLocation.getCurrentPosition();
    this.locatingType.set(null);

    if ('position' in result) {
      this.submit(type, result.position);
      return;
    }
    const reason = this.translate.instant(`geolocation.device.${result.failure}`) as string;
    if (this.mode() === 'Enforce') {
      this.registering.set(false);
      this.registerError.set(reason);
      return;
    }
    const skipped = this.translate.instant('geolocation.skipped') as string;
    this.locationNotice.set(`${reason} ${skipped}`);
    this.submit(type, null);
  }

  private submit(type: PunchType, location: DevicePosition | null): void {
    this.registering.set(true);

    this.punchService.register(type, location).subscribe({
      next: (punch) => {
        this.registered.set(punch);
        this.refreshToday();
      },
      error: (error: unknown) => {
        const code = locationErrorCodeOf(error);
        this.registerError.set(
          code
            ? (this.translate.instant(`geolocation.error.${code}`) as string)
            : resolveHttpErrorMessage(error, this.translate),
        );
        if (code === 'LocationNoticeRequired') {
          this.settings.update((settings) =>
            settings ? { ...settings, acknowledged: false } : settings,
          );
        }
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
