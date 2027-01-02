import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { forkJoin } from 'rxjs';
import { ProblemDetails } from '../../../core/models/auth.model';
import {
  GEOLOCATION_MODES,
  GeolocationMode,
  GeolocationSettings,
  WorkSite,
  WorkSiteRequest,
} from '../../../core/models/geolocation.model';
import { GeolocationApiService } from '../../../core/services/geolocation-api.service';
import { fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage, translatedErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { WorkSiteFormComponent } from '../work-site-form/work-site-form.component';

const DEFAULT_PURGE_DAYS = 90;
const MIN_PURGE_DAYS = 30;
const MAX_PURGE_DAYS = 3650;
const SERVER_MESSAGE_STATUSES = [400, 409, 422];

type SiteEditor = { site: WorkSite | null } | null;

@Component({
  selector: 'app-geolocation-settings',
  imports: [ConfirmDialogComponent, ReactiveFormsModule, TranslatePipe, WorkSiteFormComponent],
  templateUrl: './geolocation-settings.component.html',
  styleUrl: './geolocation-settings.component.scss',
})
export class GeolocationSettingsComponent implements OnInit {
  private readonly geolocationApi = inject(GeolocationApiService);
  private readonly translate = inject(TranslateService);

  protected readonly modes = GEOLOCATION_MODES;
  protected readonly minPurgeDays = MIN_PURGE_DAYS;
  protected readonly maxPurgeDays = MAX_PURGE_DAYS;

  protected readonly settings = signal<GeolocationSettings | null>(null);
  protected readonly sites = signal<WorkSite[]>([]);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  protected readonly modeSaving = signal(false);
  protected readonly modeError = signal<string | null>(null);
  protected readonly pendingMode = signal<GeolocationMode | null>(null);

  protected readonly editor = signal<SiteEditor>(null);
  protected readonly siteSaving = signal(false);
  protected readonly siteError = signal<string | null>(null);
  protected readonly sitesError = signal<string | null>(null);
  protected readonly deleteTarget = signal<WorkSite | null>(null);
  protected readonly busySiteId = signal<string | null>(null);

  protected readonly purgeDays = new FormControl<number | null>(DEFAULT_PURGE_DAYS, [
    Validators.required,
    Validators.min(MIN_PURGE_DAYS),
    Validators.max(MAX_PURGE_DAYS),
  ]);
  protected readonly purgeConfirm = signal(false);
  protected readonly purging = signal(false);
  protected readonly purgeError = signal<string | null>(null);
  protected readonly purgeCount = signal<number | null>(null);

  protected readonly mode = computed<GeolocationMode>(() => this.settings()?.mode ?? 'Off');
  protected readonly pendingModeMessage = computed(() =>
    this.pendingMode() === 'Enforce'
      ? 'geolocation.mode.confirmEnforce'
      : 'geolocation.mode.confirmOff',
  );

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    forkJoin({
      settings: this.geolocationApi.getSettings(),
      sites: this.geolocationApi.listSites(),
    }).subscribe({
      next: ({ settings, sites }) => {
        this.settings.set(settings);
        this.sites.set(sites);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected purgeDaysError() {
    return fieldError(this.purgeDays);
  }

  protected selectMode(mode: GeolocationMode): void {
    if (this.modeSaving() || mode === this.mode()) {
      return;
    }
    this.modeError.set(null);
    if (mode === 'Enforce' || mode === 'Off') {
      this.pendingMode.set(mode);
      return;
    }
    this.applyMode(mode);
  }

  protected confirmMode(): void {
    const mode = this.pendingMode();
    if (mode) {
      this.applyMode(mode);
    }
  }

  protected cancelMode(): void {
    if (!this.modeSaving()) {
      this.pendingMode.set(null);
    }
  }

  protected openCreate(): void {
    this.siteError.set(null);
    this.sitesError.set(null);
    this.editor.set({ site: null });
  }

  protected openEdit(site: WorkSite): void {
    this.siteError.set(null);
    this.sitesError.set(null);
    this.editor.set({ site });
  }

  protected closeEditor(): void {
    if (!this.siteSaving()) {
      this.editor.set(null);
      this.siteError.set(null);
    }
  }

  protected saveSite(request: WorkSiteRequest): void {
    const editor = this.editor();
    if (!editor || this.siteSaving()) {
      return;
    }
    this.siteSaving.set(true);
    this.siteError.set(null);
    const call = editor.site
      ? this.geolocationApi.updateSite(editor.site.id, request)
      : this.geolocationApi.createSite(request);
    call.subscribe({
      next: () => {
        this.siteSaving.set(false);
        this.editor.set(null);
        this.reloadSites();
      },
      error: (error: unknown) => {
        this.siteSaving.set(false);
        this.siteError.set(this.serverMessage(error));
      },
    });
  }

  protected toggleActive(site: WorkSite): void {
    if (this.busySiteId()) {
      return;
    }
    this.busySiteId.set(site.id);
    this.sitesError.set(null);
    const { id, ...fields } = site;
    this.geolocationApi.updateSite(id, { ...fields, isActive: !site.isActive }).subscribe({
      next: () => {
        this.busySiteId.set(null);
        this.reloadSites();
      },
      error: (error: unknown) => {
        this.busySiteId.set(null);
        this.sitesError.set(this.serverMessage(error));
      },
    });
  }

  protected askDelete(site: WorkSite): void {
    this.sitesError.set(null);
    this.deleteTarget.set(site);
  }

  protected cancelDelete(): void {
    if (!this.busySiteId()) {
      this.deleteTarget.set(null);
    }
  }

  protected confirmDelete(): void {
    const site = this.deleteTarget();
    if (!site || this.busySiteId()) {
      return;
    }
    this.busySiteId.set(site.id);
    this.geolocationApi.deleteSite(site.id).subscribe({
      next: () => {
        this.busySiteId.set(null);
        this.deleteTarget.set(null);
        this.reloadSites();
      },
      error: (error: unknown) => {
        this.busySiteId.set(null);
        this.deleteTarget.set(null);
        this.sitesError.set(this.serverMessage(error));
      },
    });
  }

  protected askPurge(): void {
    this.purgeError.set(null);
    this.purgeCount.set(null);
    if (this.purgeDays.invalid) {
      this.purgeDays.markAsTouched();
      return;
    }
    this.purgeConfirm.set(true);
  }

  protected cancelPurge(): void {
    if (!this.purging()) {
      this.purgeConfirm.set(false);
    }
  }

  protected confirmPurge(): void {
    const days = this.purgeDays.value;
    if (days === null || this.purging()) {
      return;
    }
    this.purging.set(true);
    this.geolocationApi.purge(Math.round(days)).subscribe({
      next: (result) => {
        this.purging.set(false);
        this.purgeConfirm.set(false);
        this.purgeCount.set(result.count);
      },
      error: (error: unknown) => {
        this.purging.set(false);
        this.purgeConfirm.set(false);
        this.purgeError.set(this.serverMessage(error));
      },
    });
  }

  private applyMode(mode: GeolocationMode): void {
    this.modeSaving.set(true);
    this.geolocationApi.setMode(mode).subscribe({
      next: (settings) => {
        this.modeSaving.set(false);
        this.pendingMode.set(null);
        this.settings.set(settings);
      },
      error: (error: unknown) => {
        this.modeSaving.set(false);
        this.pendingMode.set(null);
        this.modeError.set(this.serverMessage(error));
      },
    });
  }

  private reloadSites(): void {
    this.geolocationApi.listSites().subscribe({
      next: (sites) => this.sites.set(sites),
      error: (error: unknown) => this.sitesError.set(resolveHttpErrorMessage(error, this.translate)),
    });
  }

  private serverMessage(error: unknown): string {
    const translated = translatedErrorMessage(error, this.translate);
    if (translated) {
      return translated;
    }
    if (error instanceof HttpErrorResponse && SERVER_MESSAGE_STATUSES.includes(error.status)) {
      const problem = error.error as ProblemDetails | null;
      const message = problem?.errors?.[0]?.message ?? problem?.detail;
      if (message) {
        return message;
      }
    }
    return resolveHttpErrorMessage(error, this.translate);
  }
}
