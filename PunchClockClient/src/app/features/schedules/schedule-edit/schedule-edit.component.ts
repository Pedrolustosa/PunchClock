import { Component, OnInit, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  FormControl,
  FormGroup,
  NonNullableFormBuilder,
  ReactiveFormsModule,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { User } from '../../../core/models/user.model';
import {
  Schedule,
  UpsertScheduleRequest,
  WEEKDAYS,
  Weekday,
} from '../../../core/models/schedule.model';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { formatMinutes, parseWallTime } from '../../../core/utils/minutes';
import { atLeastOneChecked, scheduleRules } from '../../../core/validators/schedule.validators';
import { ScheduleService } from '../schedule.service';

type ScheduleField = 'startTime' | 'endTime' | 'lunchMinutes' | 'toleranceMinutes';

const GROUP_ERRORS: Partial<Record<ScheduleField, string>> = {
  endTime: 'endAfterStart',
  lunchMinutes: 'lunchTooLong',
};

@Component({
  selector: 'app-schedule-edit',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './schedule-edit.component.html',
  styleUrl: './schedule-edit.component.scss',
})
export class ScheduleEditComponent implements OnInit {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly scheduleService = inject(ScheduleService);
  private readonly translate = inject(TranslateService);
  private readonly userId = inject(ActivatedRoute).snapshot.paramMap.get('userId') ?? '';

  protected readonly weekdays = WEEKDAYS;
  protected readonly user = signal<User | null>(null);
  protected readonly schedule = signal<Schedule | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);
  protected readonly dailyLoad = signal<string | null>(null);

  protected readonly workDays = new FormGroup(
    Object.fromEntries(
      WEEKDAYS.map((day) => [day, new FormControl(false, { nonNullable: true })]),
    ) as Record<Weekday, FormControl<boolean>>,
    { validators: [atLeastOneChecked] },
  );

  protected readonly form = this.formBuilder.group(
    {
      startTime: ['', [Validators.required]],
      endTime: ['', [Validators.required]],
      lunchMinutes: [0, [Validators.required, Validators.min(0), Validators.max(240)]],
      toleranceMinutes: [0, [Validators.required, Validators.min(0), Validators.max(60)]],
      workDays: this.workDays,
    },
    { validators: [scheduleRules] },
  );

  constructor() {
    this.form.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe(() => {
        this.dailyLoad.set(this.computeDailyLoad());
        if (this.form.dirty) {
          this.saveSuccess.set(false);
        }
      });
  }

  ngOnInit(): void {
    this.loadSchedule();
  }

  protected loadSchedule(): void {
    this.loading.set(true);
    this.loadError.set(null);

    this.scheduleService.loadOne(this.userId).subscribe({
      next: ({ user, schedule }) => {
        this.user.set(user);
        this.applySchedule(schedule);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected errorOf(name: ScheduleField): FieldError | null {
    const control = this.form.controls[name];
    const own = fieldError(control);
    if (own || !(control.touched || control.dirty)) {
      return own;
    }
    const groupError = GROUP_ERRORS[name];
    return groupError && this.form.hasError(groupError) ? { key: `validation.${groupError}` } : null;
  }

  protected daysError(): FieldError | null {
    return fieldError(this.workDays);
  }

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const { startTime, endTime, lunchMinutes, toleranceMinutes } = this.form.getRawValue();
    const payload: UpsertScheduleRequest = {
      startTime: startTime.slice(0, 5),
      endTime: endTime.slice(0, 5),
      lunchMinutes,
      toleranceMinutes,
      workDays: WEEKDAYS.filter((day) => this.workDays.controls[day].value),
    };

    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);

    this.scheduleService.save(this.userId, payload).subscribe({
      next: (schedule) => {
        this.applySchedule(schedule);
        this.saving.set(false);
        this.saveSuccess.set(true);
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private applySchedule(schedule: Schedule): void {
    this.schedule.set(schedule);
    this.form.setValue({
      startTime: schedule.startTime,
      endTime: schedule.endTime,
      lunchMinutes: schedule.lunchMinutes,
      toleranceMinutes: schedule.toleranceMinutes,
      workDays: Object.fromEntries(
        WEEKDAYS.map((day) => [day, schedule.workDays.includes(day)]),
      ) as Record<Weekday, boolean>,
    });
    this.form.markAsPristine();
    this.form.markAsUntouched();
  }

  private computeDailyLoad(): string | null {
    const { startTime, endTime, lunchMinutes } = this.form.controls;
    if (startTime.invalid || endTime.invalid || lunchMinutes.invalid) {
      return null;
    }
    if (this.form.hasError('endAfterStart') || this.form.hasError('lunchTooLong')) {
      return null;
    }
    const start = parseWallTime(startTime.value);
    const end = parseWallTime(endTime.value);
    if (start === null || end === null) {
      return null;
    }
    return formatMinutes(end - start - lunchMinutes.value);
  }
}
