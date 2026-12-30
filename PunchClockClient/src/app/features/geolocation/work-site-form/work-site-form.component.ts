import { Component, OnInit, inject, input, output, signal } from '@angular/core';
import { FormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { WorkSite, WorkSiteRequest } from '../../../core/models/geolocation.model';
import { DeviceLocationService } from '../../../core/services/device-location.service';
import { FieldError, fieldError } from '../../../core/utils/form-errors';

export const MAX_SITE_NAME_LENGTH = 80;
export const MIN_RADIUS_METERS = 20;
export const MAX_RADIUS_METERS = 5000;
const COORDINATE_DECIMALS = 5;

function roundCoordinate(value: number): number {
  return Number(value.toFixed(COORDINATE_DECIMALS));
}

@Component({
  selector: 'app-work-site-form',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './work-site-form.component.html',
  styleUrl: './work-site-form.component.scss',
})
export class WorkSiteFormComponent implements OnInit {
  readonly site = input<WorkSite | null>(null);
  readonly saving = input(false);
  readonly error = input<string | null>(null);

  readonly saved = output<WorkSiteRequest>();
  readonly cancelled = output<void>();

  private readonly formBuilder = inject(FormBuilder);
  private readonly deviceLocation = inject(DeviceLocationService);
  private readonly translate = inject(TranslateService);

  protected readonly maxNameLength = MAX_SITE_NAME_LENGTH;
  protected readonly minRadius = MIN_RADIUS_METERS;
  protected readonly maxRadius = MAX_RADIUS_METERS;
  protected readonly locating = signal(false);
  protected readonly locationError = signal<string | null>(null);

  protected readonly form = this.formBuilder.nonNullable.group({
    name: ['', [Validators.required, Validators.maxLength(MAX_SITE_NAME_LENGTH)]],
    latitude: this.formBuilder.control<number | null>(null, [
      Validators.required,
      Validators.min(-90),
      Validators.max(90),
    ]),
    longitude: this.formBuilder.control<number | null>(null, [
      Validators.required,
      Validators.min(-180),
      Validators.max(180),
    ]),
    radiusMeters: this.formBuilder.control<number | null>(100, [
      Validators.required,
      Validators.min(MIN_RADIUS_METERS),
      Validators.max(MAX_RADIUS_METERS),
    ]),
    isActive: [true],
  });

  ngOnInit(): void {
    const site = this.site();
    if (site) {
      this.form.setValue({
        name: site.name,
        latitude: site.latitude,
        longitude: site.longitude,
        radiusMeters: site.radiusMeters,
        isActive: site.isActive,
      });
    }
  }

  protected errorOf(name: keyof typeof this.form.controls): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected async useMyLocation(): Promise<void> {
    if (this.locating()) {
      return;
    }
    this.locating.set(true);
    this.locationError.set(null);
    const result = await this.deviceLocation.getCurrentPosition();
    this.locating.set(false);
    if ('failure' in result) {
      this.locationError.set(this.translate.instant(`geolocation.device.${result.failure}`) as string);
      return;
    }
    this.form.patchValue({
      latitude: roundCoordinate(result.position.latitude),
      longitude: roundCoordinate(result.position.longitude),
    });
    this.form.controls.latitude.markAsDirty();
    this.form.controls.longitude.markAsDirty();
  }

  protected submit(): void {
    if (this.form.invalid || this.saving()) {
      this.form.markAllAsTouched();
      return;
    }
    const value = this.form.getRawValue();
    this.saved.emit({
      name: value.name.trim(),
      latitude: Number(value.latitude),
      longitude: Number(value.longitude),
      radiusMeters: Math.round(Number(value.radiusMeters)),
      isActive: value.isActive,
    });
  }
}
