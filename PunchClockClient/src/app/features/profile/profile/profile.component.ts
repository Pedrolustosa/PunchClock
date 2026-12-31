import { Component, OnInit, inject, signal } from '@angular/core';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { UpdateProfileRequest } from '../../../core/models/auth.model';
import { Schedule } from '../../../core/models/schedule.model';
import { User } from '../../../core/models/user.model';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import {
  PHONE_PATTERN,
  matchesSibling,
  passwordStrength,
} from '../../../core/validators/password.validators';
import { ScheduleEffectiveComponent } from '../../../shared/schedule-effective/schedule-effective.component';
import { ScheduleSummaryComponent } from '../../../shared/schedule-summary/schedule-summary.component';
import { ScheduleService } from '../../schedules/schedule.service';
import { ProfileService } from '../profile.service';

type ProfileField = 'fullName' | 'phoneNumber';
type PasswordField = 'currentPassword' | 'newPassword' | 'confirmNewPassword';

@Component({
  selector: 'app-profile',
  imports: [ReactiveFormsModule, TranslatePipe, ScheduleSummaryComponent, ScheduleEffectiveComponent],
  templateUrl: './profile.component.html',
  styleUrl: './profile.component.scss',
})
export class ProfileComponent implements OnInit {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly profileService = inject(ProfileService);
  private readonly translate = inject(TranslateService);
  private readonly scheduleService = inject(ScheduleService);

  protected readonly user = signal<User | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);
  protected readonly changingPassword = signal(false);
  protected readonly schedule = signal<Schedule | null>(null);
  protected readonly scheduleLoading = signal(true);
  protected readonly scheduleError = signal<string | null>(null);

  protected readonly passwordGroup = this.formBuilder.group({
    currentPassword: ['', [Validators.required]],
    newPassword: ['', [Validators.required, Validators.minLength(8), passwordStrength]],
    confirmNewPassword: ['', [Validators.required, matchesSibling('newPassword')]],
  });

  protected readonly form = this.formBuilder.group({
    fullName: ['', [Validators.required, Validators.maxLength(150)]],
    phoneNumber: ['', [Validators.maxLength(30), Validators.pattern(PHONE_PATTERN)]],
    password: this.passwordGroup,
  });

  constructor() {
    this.passwordGroup.disable();
    this.passwordGroup.controls.newPassword.valueChanges.subscribe(() =>
      this.passwordGroup.controls.confirmNewPassword.updateValueAndValidity(),
    );
  }

  ngOnInit(): void {
    this.loadProfile();
    this.loadSchedule();
  }

  protected loadSchedule(): void {
    this.scheduleLoading.set(true);
    this.scheduleError.set(null);

    this.scheduleService.loadMine().subscribe({
      next: (schedule) => {
        this.schedule.set(schedule);
        this.scheduleLoading.set(false);
      },
      error: (error: unknown) => {
        this.scheduleLoading.set(false);
        this.scheduleError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected loadProfile(): void {
    this.loading.set(true);
    this.loadError.set(null);

    this.profileService.load().subscribe({
      next: (user) => {
        this.applyUser(user);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected errorOf(name: ProfileField): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected passwordErrorOf(name: PasswordField): FieldError | null {
    return fieldError(this.passwordGroup.controls[name]);
  }

  protected togglePasswordChange(): void {
    if (this.changingPassword()) {
      this.passwordGroup.reset();
      this.passwordGroup.disable();
      this.changingPassword.set(false);
      return;
    }
    this.passwordGroup.enable();
    this.changingPassword.set(true);
  }

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const { fullName, phoneNumber } = this.form.getRawValue();
    const payload: UpdateProfileRequest = {
      fullName: fullName.trim(),
      phoneNumber: phoneNumber.trim() || null,
    };

    if (this.changingPassword()) {
      const { currentPassword, newPassword } = this.passwordGroup.getRawValue();
      payload.currentPassword = currentPassword;
      payload.newPassword = newPassword;
    }

    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);

    this.profileService.update(payload).subscribe({
      next: (user) => {
        this.applyUser(user);
        this.saving.set(false);
        this.saveSuccess.set(true);
        if (this.changingPassword()) {
          this.togglePasswordChange();
        }
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private applyUser(user: User): void {
    this.user.set(user);
    this.form.patchValue({ fullName: user.fullName, phoneNumber: user.phoneNumber ?? '' });
    this.form.markAsPristine();
  }
}
