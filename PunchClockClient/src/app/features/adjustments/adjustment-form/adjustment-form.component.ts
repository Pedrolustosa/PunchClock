import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  ValidatorFn,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import { ADJUSTMENT_WINDOW_DAYS } from '../../../core/constants/adjustments';
import {
  ADJUSTMENT_KINDS,
  AdjustmentKind,
  CreateAdjustmentPayload,
  PUNCH_TYPE_LABEL_KEYS,
} from '../../../core/models/adjustment.model';
import { PUNCH_TYPES, Punch, PunchType } from '../../../core/models/punch.model';
import { Timesheet } from '../../../core/models/timesheet.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatTime } from '../../../core/utils/time-format';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { closedMonthOf, resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { TimesheetService } from '../../timesheet/timesheet.service';
import { AdjustmentService } from '../adjustment.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const MIN_REASON_LENGTH = 5;
const MAX_REASON_LENGTH = 300;

interface DayPunch {
  key: string;
  type: PunchType;
  time: string;
  changed: boolean;
}

type SheetResult = { month: string; sheet: Timesheet } | { month: string; error: unknown };

function todayIn(timeZone?: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone,
  }).format(new Date());
}

function shiftDays(date: string, days: number): string {
  const [year, month, day] = date.split('-').map(Number);
  return new Date(Date.UTC(year, month - 1, day + days)).toISOString().slice(0, 10);
}

function trimmedLength(control: AbstractControl): ValidationErrors | null {
  const length = String(control.value ?? '').trim().length;
  if (length === 0) {
    return { required: true };
  }
  if (length < MIN_REASON_LENGTH) {
    return { minlength: { requiredLength: MIN_REASON_LENGTH, actualLength: length } };
  }
  if (length > MAX_REASON_LENGTH) {
    return { maxlength: { requiredLength: MAX_REASON_LENGTH, actualLength: length } };
  }
  return null;
}

@Component({
  selector: 'app-adjustment-form',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './adjustment-form.component.html',
  styleUrl: './adjustment-form.component.scss',
})
export class AdjustmentFormComponent {
  private readonly adjustmentService = inject(AdjustmentService);
  private readonly timesheetService = inject(TimesheetService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly months = new Subject<string>();

  protected readonly kinds = ADJUSTMENT_KINDS;
  protected readonly punchTypes = PUNCH_TYPES;
  protected readonly typeKeys = PUNCH_TYPE_LABEL_KEYS;
  protected readonly maxReasonLength = MAX_REASON_LENGTH;

  protected readonly sheet = signal<Timesheet | null>(null);
  protected readonly sheetMonth = signal<string | null>(null);
  protected readonly loadingDay = signal(false);
  protected readonly dayError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);

  private readonly timeZone = signal<string | undefined>(undefined);
  private readonly displayTimeZone = computed(() => this.workTimeZone.resolve(this.timeZone()));
  protected readonly maxDate = computed(() => todayIn(this.timeZone()));
  protected readonly minDate = computed(() => shiftDays(this.maxDate(), -ADJUSTMENT_WINDOW_DAYS));

  private readonly dateInWindow: ValidatorFn = (control) => {
    const value = String(control.value ?? '');
    if (!DATE_PATTERN.test(value)) {
      return value ? { date: true } : { required: true };
    }
    if (value > this.maxDate()) {
      return { maxDate: true };
    }
    if (value < this.minDate()) {
      return { minDate: true };
    }
    return null;
  };

  protected readonly form = inject(FormBuilder).nonNullable.group({
    workDate: ['', this.dateInWindow],
    kind: ['Add' as AdjustmentKind],
    punchType: ['' as PunchType | ''],
    time: [''],
    targetId: [''],
    newTime: [''],
    reason: ['', trimmedLength],
  });

  private readonly values = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );

  protected readonly kind = computed(() => this.values().kind ?? 'Add');
  protected readonly dayPunches = computed<Punch[]>(() => {
    const date = this.values().workDate;
    const sheet = this.sheet();
    if (!sheet || !date || sheet.month !== date.slice(0, 7)) {
      return [];
    }
    const punches = sheet.days.find((day) => day.date === date)?.punches ?? [];
    return [...punches].sort((a, b) => PUNCH_TYPES.indexOf(a.type) - PUNCH_TYPES.indexOf(b.type));
  });
  protected readonly hasPunches = computed(() => this.dayPunches().length > 0);
  protected readonly reasonCount = computed(() => String(this.values().reason ?? '').trim().length);

  protected readonly before = computed<DayPunch[]>(() =>
    this.dayPunches().map((punch) => ({
      key: punch.id,
      type: punch.type,
      time: this.punchTime(punch.punchedAt),
      changed: false,
    })),
  );

  protected readonly after = computed<DayPunch[]>(() => {
    const values = this.values();
    const current = this.before();
    let result: DayPunch[] = current;
    if (values.kind === 'Add') {
      result =
        values.punchType && values.time
          ? [...current, { key: 'new', type: values.punchType, time: values.time, changed: true }]
          : current;
    } else if (values.kind === 'Change') {
      result = current.map((punch) =>
        punch.key === values.targetId && values.newTime
          ? { ...punch, time: values.newTime, changed: true }
          : punch,
      );
    } else if (values.kind === 'Remove') {
      result = current.filter((punch) => punch.key !== values.targetId);
    }
    return [...result].sort(
      (a, b) => PUNCH_TYPES.indexOf(a.type) - PUNCH_TYPES.indexOf(b.type),
    );
  });

  constructor() {
    this.months
      .pipe(
        switchMap((month) =>
          this.timesheetService.loadMine(month).pipe(
            map((sheet): SheetResult => ({ month, sheet })),
            catchError((error: unknown) => of<SheetResult>({ month, error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applySheet(result));

    this.form.controls.workDate.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe((date) => this.onDateChange(date));
    this.form.controls.kind.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.updateValidators());

    const requested = this.route.snapshot.queryParamMap.get('date') ?? '';
    this.updateValidators();
    this.form.controls.workDate.setValue(DATE_PATTERN.test(requested) ? requested : this.maxDate());
  }

  protected typeLabel(type: PunchType): string {
    return this.translate.instant(this.typeKeys[type]) as string;
  }

  protected punchTime(value: string): string {
    return formatTime(value, this.locale(), this.displayTimeZone());
  }

  protected dateLabel(value: string): string {
    return this.dateFormatter().format(new Date(value));
  }

  protected isKindDisabled(kind: AdjustmentKind): boolean {
    return kind !== 'Add' && !this.hasPunches();
  }

  protected errorOf(name: 'workDate' | 'punchType' | 'time' | 'targetId' | 'newTime' | 'reason'): FieldError | null {
    const control = this.form.controls[name];
    if (!control.errors || !(control.touched || control.dirty)) {
      return null;
    }
    if (control.errors['maxDate']) {
      return { key: 'validation.max', params: { max: this.dateLabel(this.maxDate()) } };
    }
    if (control.errors['minDate']) {
      return { key: 'validation.min', params: { min: this.dateLabel(this.minDate()) } };
    }
    if (control.errors['date']) {
      return { key: 'validation.required' };
    }
    return fieldError(control);
  }

  protected selectTarget(event: Event): void {
    const targetId = (event.target as HTMLSelectElement).value;
    this.form.controls.targetId.setValue(targetId);
    this.form.controls.targetId.markAsDirty();
    const punch = this.dayPunches().find((item) => item.id === targetId);
    if (punch && this.kind() === 'Change' && !this.form.controls.newTime.value) {
      this.form.controls.newTime.setValue(this.toInputTime(punch.punchedAt));
    }
  }

  protected submit(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid || this.saving()) {
      return;
    }
    this.saving.set(true);
    this.saveError.set(null);
    this.adjustmentService.create(this.payload()).subscribe({
      next: () => {
        this.saving.set(false);
        void this.router.navigate(['/adjustments'], { state: { adjustmentNotice: 'created' } });
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveError.set(
          error instanceof HttpErrorResponse && error.status === 409 && !closedMonthOf(error)
            ? (this.translate.instant('adjustments.form.duplicate') as string)
            : resolveHttpErrorMessage(error, this.translate),
        );
      },
    });
  }

  private payload(): CreateAdjustmentPayload {
    const values = this.form.getRawValue();
    const base = { kind: values.kind, workDate: values.workDate, reason: values.reason.trim() };
    if (values.kind === 'Add') {
      return { ...base, punchType: values.punchType as PunchType, requestedTime: values.time };
    }
    if (values.kind === 'Change') {
      return { ...base, punchId: values.targetId, requestedTime: values.newTime };
    }
    return { ...base, punchId: values.targetId };
  }

  private onDateChange(date: string): void {
    this.form.controls.targetId.setValue('');
    this.syncKind();
    if (!DATE_PATTERN.test(date) || date > this.maxDate()) {
      return;
    }
    const month = date.slice(0, 7);
    if (month === this.sheetMonth() && !this.dayError()) {
      return;
    }
    this.loadingDay.set(true);
    this.dayError.set(null);
    this.months.next(month);
  }

  private applySheet(result: SheetResult): void {
    this.loadingDay.set(false);
    if ('error' in result) {
      this.sheet.set(null);
      this.sheetMonth.set(null);
      this.dayError.set(resolveHttpErrorMessage(result.error, this.translate));
      this.syncKind();
      return;
    }
    this.timeZone.set(result.sheet.timeZone);
    this.sheet.set(result.sheet);
    this.sheetMonth.set(result.month);
    this.form.controls.workDate.updateValueAndValidity({ emitEvent: false });
    this.syncKind();
  }

  private syncKind(): void {
    if (this.isKindDisabled(this.form.controls.kind.value)) {
      this.form.controls.kind.setValue('Add');
    }
  }

  private updateValidators(): void {
    const kind = this.form.controls.kind.value;
    const rules: Record<'punchType' | 'time' | 'targetId' | 'newTime', boolean> = {
      punchType: kind === 'Add',
      time: kind === 'Add',
      targetId: kind !== 'Add',
      newTime: kind === 'Change',
    };
    for (const [name, required] of Object.entries(rules) as [keyof typeof rules, boolean][]) {
      const control = this.form.controls[name];
      control.setValidators(required ? Validators.required : null);
      control.updateValueAndValidity({ emitEvent: false });
    }
  }

  private toInputTime(value: string): string {
    return formatTime(value, 'en-GB', this.displayTimeZone());
  }
}
