import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, input, output, signal } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import {
  HOLIDAY_KINDS,
  Holiday,
  HolidayKind,
  MAX_HOLIDAY_NAME_LENGTH,
  MAX_HOLIDAY_YEAR,
  MIN_HOLIDAY_NAME_LENGTH,
  MIN_HOLIDAY_YEAR,
} from '../../../core/models/holiday.model';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { closedMonthOf, resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { HolidayService } from '../holiday.service';

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const MIN_DATE = `${MIN_HOLIDAY_YEAR}-01-01`;
const MAX_DATE = `${MAX_HOLIDAY_YEAR}-12-31`;

function dateInRange(control: AbstractControl): ValidationErrors | null {
  const value = String(control.value ?? '');
  if (!DATE_PATTERN.test(value)) {
    return { required: true };
  }
  if (value < MIN_DATE) {
    return { min: { min: MIN_DATE } };
  }
  if (value > MAX_DATE) {
    return { max: { max: MAX_DATE } };
  }
  return null;
}

function nameLength(control: AbstractControl): ValidationErrors | null {
  const length = String(control.value ?? '').trim().length;
  if (length === 0) {
    return { required: true };
  }
  if (length < MIN_HOLIDAY_NAME_LENGTH) {
    return { minlength: { requiredLength: MIN_HOLIDAY_NAME_LENGTH, actualLength: length } };
  }
  if (length > MAX_HOLIDAY_NAME_LENGTH) {
    return { maxlength: { requiredLength: MAX_HOLIDAY_NAME_LENGTH, actualLength: length } };
  }
  return null;
}

@Component({
  selector: 'app-holiday-form',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './holiday-form.component.html',
  styleUrl: './holiday-form.component.scss',
})
export class HolidayFormComponent implements OnInit {
  private readonly holidayService = inject(HolidayService);
  private readonly translate = inject(TranslateService);

  readonly year = input.required<number>();
  readonly saved = output<Holiday>();
  readonly cancelled = output<void>();

  protected readonly kinds = HOLIDAY_KINDS;
  protected readonly minDate = MIN_DATE;
  protected readonly maxDate = MAX_DATE;
  protected readonly maxNameLength = MAX_HOLIDAY_NAME_LENGTH;
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group({
    date: ['', dateInRange],
    name: ['', nameLength],
    kind: ['National' as HolidayKind],
  });

  private readonly values = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });

  protected readonly nameCount = computed(() => String(this.values().name ?? '').trim().length);

  ngOnInit(): void {
    this.form.controls.date.setValue(`${this.year()}-01-01`);
  }

  protected errorOf(name: 'date' | 'name'): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected submit(): void {
    this.form.markAllAsTouched();
    const values = this.form.getRawValue();
    if (this.form.invalid || this.saving()) {
      return;
    }
    this.saving.set(true);
    this.saveError.set(null);
    this.holidayService
      .create({ date: values.date, name: values.name.trim(), kind: values.kind })
      .subscribe({
        next: (holiday) => {
          this.saving.set(false);
          this.saved.emit(holiday);
        },
        error: (error: unknown) => {
          this.saving.set(false);
          this.saveError.set(
            error instanceof HttpErrorResponse && error.status === 409 && !closedMonthOf(error)
              ? (this.translate.instant('holidays.form.exists') as string)
              : resolveHttpErrorMessage(error, this.translate),
          );
        },
      });
  }
}
