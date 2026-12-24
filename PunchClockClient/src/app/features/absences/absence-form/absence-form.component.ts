import { HttpErrorResponse } from '@angular/common/http';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed, toSignal } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import {
  ABSENCE_KINDS,
  AbsenceKind,
  CreateAbsencePayload,
  MAX_ABSENCE_DAYS,
  MAX_ABSENCE_NOTE_LENGTH,
} from '../../../core/models/absence.model';
import { Employee } from '../../../core/models/employee.model';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { closedMonthOf, resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { EmployeeService } from '../../employees/employee.service';
import { AbsenceService } from '../absence.service';

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const DAY_MS = 86_400_000;

function todayIn(): string {
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
  }).format(new Date());
}

function toUtc(value: string): number {
  const [year, month, day] = value.split('-').map(Number);
  return Date.UTC(year, month - 1, day);
}

function countDays(start: string, end: string): number | null {
  if (!DATE_PATTERN.test(start) || !DATE_PATTERN.test(end) || end < start) {
    return null;
  }
  return Math.round((toUtc(end) - toUtc(start)) / DAY_MS) + 1;
}

function validDate(control: AbstractControl): ValidationErrors | null {
  return DATE_PATTERN.test(String(control.value ?? '')) ? null : { required: true };
}

function trimmedMax(control: AbstractControl): ValidationErrors | null {
  const length = String(control.value ?? '').trim().length;
  return length > MAX_ABSENCE_NOTE_LENGTH
    ? { maxlength: { requiredLength: MAX_ABSENCE_NOTE_LENGTH, actualLength: length } }
    : null;
}

function periodRule(group: AbstractControl): ValidationErrors | null {
  const start = String(group.get('startDate')?.value ?? '');
  const end = String(group.get('endDate')?.value ?? '');
  if (!DATE_PATTERN.test(start) || !DATE_PATTERN.test(end)) {
    return null;
  }
  if (end < start) {
    return { endBeforeStart: true };
  }
  const days = countDays(start, end) ?? 0;
  return days > MAX_ABSENCE_DAYS ? { tooLong: true } : null;
}

@Component({
  selector: 'app-absence-form',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './absence-form.component.html',
  styleUrl: './absence-form.component.scss',
})
export class AbsenceFormComponent {
  private readonly absenceService = inject(AbsenceService);
  private readonly employeeService = inject(EmployeeService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly kinds = ABSENCE_KINDS;
  protected readonly maxNoteLength = MAX_ABSENCE_NOTE_LENGTH;

  protected readonly employees = signal<Employee[]>([]);
  protected readonly loadingEmployees = signal(true);
  protected readonly employeesError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);

  protected readonly form = inject(FormBuilder).nonNullable.group(
    {
      userId: ['', Validators.required],
      kind: ['Vacation' as AbsenceKind],
      startDate: [todayIn(), validDate],
      endDate: [todayIn(), validDate],
      note: ['', trimmedMax],
    },
    { validators: periodRule },
  );

  private readonly values = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });

  protected readonly kind = computed(() => this.values().kind ?? 'Vacation');
  protected readonly startDate = computed(() => this.values().startDate ?? '');
  protected readonly totalDays = computed(() =>
    countDays(this.values().startDate ?? '', this.values().endDate ?? ''),
  );
  protected readonly tooLong = computed(() => (this.totalDays() ?? 0) > MAX_ABSENCE_DAYS);
  protected readonly noteCount = computed(() => String(this.values().note ?? '').trim().length);

  constructor() {
    this.form.controls.startDate.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe((start) => this.syncEndDate(start));
    this.form.controls.endDate.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.syncEndDate(this.form.controls.startDate.value));
    this.loadEmployees();
  }

  protected loadEmployees(): void {
    this.loadingEmployees.set(true);
    this.employeesError.set(null);
    this.employeeService.list({ search: '', status: 'active', page: 1, pageSize: 100 }).subscribe({
      next: (page) => {
        this.loadingEmployees.set(false);
        this.employees.set(page.items);
        const requested = this.route.snapshot.queryParamMap.get('userId');
        if (requested && page.items.some((employee) => employee.id === requested)) {
          this.form.controls.userId.setValue(requested);
        }
      },
      error: (error: unknown) => {
        this.loadingEmployees.set(false);
        this.employeesError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected errorOf(name: 'userId' | 'startDate' | 'endDate' | 'note'): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected submit(): void {
    this.form.markAllAsTouched();
    if (this.form.invalid || this.saving()) {
      return;
    }
    this.saving.set(true);
    this.saveError.set(null);
    this.absenceService.create(this.payload()).subscribe({
      next: () => {
        this.saving.set(false);
        void this.router.navigate(['/absences'], { state: { absenceNotice: 'created' } });
      },
      error: (error: unknown) => {
        this.saving.set(false);
        this.saveError.set(
          error instanceof HttpErrorResponse && error.status === 409 && !closedMonthOf(error)
            ? (this.translate.instant('absences.form.overlap') as string)
            : resolveHttpErrorMessage(error, this.translate),
        );
      },
    });
  }

  private payload(): CreateAbsencePayload {
    const values = this.form.getRawValue();
    const note = values.note.trim();
    return {
      userId: values.userId,
      kind: values.kind,
      startDate: values.startDate,
      endDate: values.endDate,
      note: note || null,
    };
  }

  private syncEndDate(start: string): void {
    if (!DATE_PATTERN.test(start)) {
      return;
    }
    const control = this.form.controls.endDate;
    if (!control.dirty || !DATE_PATTERN.test(control.value) || control.value < start) {
      control.setValue(start, { emitEvent: false });
    }
  }
}
