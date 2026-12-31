import { Component, OnInit, computed, inject, signal } from '@angular/core';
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
import { forkJoin } from 'rxjs';
import { User } from '../../../core/models/user.model';
import {
  Schedule,
  ScheduleVersion,
  UpsertScheduleRequest,
  WEEKDAYS,
  Weekday,
} from '../../../core/models/schedule.model';
import { LanguageService } from '../../../core/services/language.service';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import {
  LOCALES,
  formatIsoDate,
  formatMonthKey,
  shiftDays,
  todayIn,
} from '../../../core/utils/iso-date';
import { formatMinutes, parseWallTime } from '../../../core/utils/minutes';
import {
  atLeastOneChecked,
  dateWithin,
  scheduleRules,
} from '../../../core/validators/schedule.validators';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { ScheduleEffectiveComponent } from '../../../shared/schedule-effective/schedule-effective.component';
import { ScheduleService } from '../schedule.service';

type ScheduleField = 'startTime' | 'endTime' | 'lunchMinutes' | 'toleranceMinutes';

const GROUP_ERRORS: Partial<Record<ScheduleField, string>> = {
  endTime: 'endAfterStart',
  lunchMinutes: 'lunchTooLong',
};

const MIN_EFFECTIVE_FROM = '2000-01-02';
const MAX_DAYS_AHEAD = 366;

@Component({
  selector: 'app-schedule-edit',
  imports: [
    ReactiveFormsModule,
    RouterLink,
    TranslatePipe,
    ConfirmDialogComponent,
    ScheduleEffectiveComponent,
  ],
  templateUrl: './schedule-edit.component.html',
  styleUrl: './schedule-edit.component.scss',
})
export class ScheduleEditComponent implements OnInit {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly scheduleService = inject(ScheduleService);
  private readonly translate = inject(TranslateService);
  private readonly languageService = inject(LanguageService);
  private readonly userId = inject(ActivatedRoute).snapshot.paramMap.get('userId') ?? '';
  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  protected readonly weekdays = WEEKDAYS;
  protected readonly today = todayIn();
  protected readonly minDate = MIN_EFFECTIVE_FROM;
  protected readonly maxDate = shiftDays(this.today, MAX_DAYS_AHEAD);
  protected readonly user = signal<User | null>(null);
  protected readonly schedule = signal<Schedule | null>(null);
  protected readonly history = signal<ScheduleVersion[]>([]);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);
  protected readonly affectedMonths = signal<string[]>([]);
  protected readonly pendingPayload = signal<UpsertScheduleRequest | null>(null);
  protected readonly dailyLoad = signal<string | null>(null);

  protected readonly affectedMonthsText = computed(() =>
    this.affectedMonths()
      .map((month) => formatMonthKey(month, this.locale()))
      .join(', '),
  );
  protected readonly historyRows = computed(() =>
    this.history().map((version) => ({
      key: version.effectiveFrom,
      date: formatIsoDate(version.effectiveFrom, this.locale()),
      version,
      daily: formatMinutes(version.dailyMinutes),
    })),
  );

  protected readonly workDays = new FormGroup(
    Object.fromEntries(
      WEEKDAYS.map((day) => [day, new FormControl(false, { nonNullable: true })]),
    ) as Record<Weekday, FormControl<boolean>>,
    { validators: [atLeastOneChecked] },
  );

  protected readonly effectiveFrom = new FormControl(this.today, {
    nonNullable: true,
    validators: [Validators.required, dateWithin(MIN_EFFECTIVE_FROM, this.maxDate)],
  });

  protected readonly form = this.formBuilder.group(
    {
      startTime: ['', [Validators.required]],
      endTime: ['', [Validators.required]],
      lunchMinutes: [0, [Validators.required, Validators.min(0), Validators.max(240)]],
      toleranceMinutes: [0, [Validators.required, Validators.min(0), Validators.max(60)]],
      workDays: this.workDays,
      effectiveFrom: this.effectiveFrom,
    },
    { validators: [scheduleRules] },
  );

  constructor() {
    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      this.dailyLoad.set(this.computeDailyLoad());
      if (this.form.dirty) {
        this.saveSuccess.set(false);
        this.affectedMonths.set([]);
      }
    });
  }

  ngOnInit(): void {
    this.loadSchedule();
  }

  protected loadSchedule(): void {
    this.loading.set(true);
    this.loadError.set(null);

    forkJoin({
      current: this.scheduleService.loadOne(this.userId),
      history: this.scheduleService.loadHistory(this.userId),
    }).subscribe({
      next: ({ current, history }) => {
        this.user.set(current.user);
        this.history.set(history);
        this.applySchedule(current.schedule);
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

  protected effectiveFromError(): FieldError | null {
    const control = this.effectiveFrom;
    if (control.hasError('dateRange') && (control.touched || control.dirty)) {
      return {
        key: 'validation.dateRange',
        params: {
          min: formatIsoDate(this.minDate, this.locale()),
          max: formatIsoDate(this.maxDate, this.locale()),
        },
      };
    }
    return fieldError(control);
  }

  protected daysError(): FieldError | null {
    return fieldError(this.workDays);
  }

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const { startTime, endTime, lunchMinutes, toleranceMinutes, effectiveFrom } =
      this.form.getRawValue();
    const payload: UpsertScheduleRequest = {
      startTime: startTime.slice(0, 5),
      endTime: endTime.slice(0, 5),
      lunchMinutes,
      toleranceMinutes,
      workDays: WEEKDAYS.filter((day) => this.workDays.controls[day].value),
      ...(effectiveFrom === this.today ? {} : { effectiveFrom }),
    };

    if (effectiveFrom < this.today) {
      this.pendingPayload.set(payload);
      return;
    }
    this.save(payload);
  }

  protected confirmRetroactive(): void {
    const payload = this.pendingPayload();
    this.pendingPayload.set(null);
    if (payload) {
      this.save(payload);
    }
  }

  protected cancelRetroactive(): void {
    this.pendingPayload.set(null);
  }

  private save(payload: UpsertScheduleRequest): void {
    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);
    this.affectedMonths.set([]);

    this.scheduleService.save(this.userId, payload).subscribe({
      next: (saved) => {
        this.refreshAfterSave(saved.affectedPastMonths);
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private refreshAfterSave(affected: string[]): void {
    forkJoin({
      current: this.scheduleService.loadOne(this.userId),
      history: this.scheduleService.loadHistory(this.userId),
    }).subscribe({
      next: ({ current, history }) => {
        this.history.set(history);
        this.applySchedule(current.schedule);
        this.saving.set(false);
        this.saveSuccess.set(true);
        this.affectedMonths.set(affected);
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveSuccess.set(true);
        this.affectedMonths.set(affected);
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
      effectiveFrom: this.today,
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
