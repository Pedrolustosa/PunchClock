import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  OnInit,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { ENTRY_KINDS, EntryKind, HourBankEntry } from '../../../core/models/hour-bank.model';
import { formatSignedDuration } from '../../../core/utils/duration';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { HourBankService } from '../hour-bank.service';

const MIN_MINUTES = 1;
const MAX_MINUTES = 6000;
const MIN_REASON_LENGTH = 3;
const MAX_REASON_LENGTH = 200;

let nextFormId = 0;

function todayIn(timeZone: string): string {
  return new Intl.DateTimeFormat('en-CA', {
    year: 'numeric',
    month: '2-digit',
    day: '2-digit',
    timeZone,
  }).format(new Date());
}

function totalMinutes(hours: unknown, minutes: unknown): number {
  return Math.floor(Number(hours) || 0) * 60 + Math.floor(Number(minutes) || 0);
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

function amountInRange(group: AbstractControl): ValidationErrors | null {
  const total = totalMinutes(group.get('hours')?.value, group.get('minutes')?.value);
  return total >= MIN_MINUTES && total <= MAX_MINUTES ? null : { amount: true };
}

@Component({
  selector: 'app-entry-form',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './entry-form.component.html',
  styleUrl: './entry-form.component.scss',
  host: { '(document:keydown.escape)': 'cancel()' },
})
export class EntryFormComponent implements OnInit, AfterViewInit, OnDestroy {
  private readonly hourBankService = inject(HourBankService);
  private readonly translate = inject(TranslateService);

  readonly userId = input.required<string>();
  readonly currentBalanceSeconds = input.required<number>();
  readonly timeZone = input.required<string>();

  readonly saved = output<HourBankEntry>();
  readonly cancelled = output<void>();

  protected readonly kinds = ENTRY_KINDS;
  protected readonly maxReasonLength = MAX_REASON_LENGTH;
  protected readonly titleId = `entry-form-title-${nextFormId}`;
  protected readonly hintId = `entry-form-hint-${nextFormId++}`;
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly submitted = signal(false);
  protected readonly today = computed(() => todayIn(this.timeZone()));

  protected readonly form = inject(FormBuilder).nonNullable.group(
    {
      kind: ['Credit' as EntryKind, Validators.required],
      hours: [0, [Validators.min(0), Validators.max(100)]],
      minutes: [0, [Validators.min(0), Validators.max(59)]],
      workDate: ['', Validators.required],
      reason: ['', trimmedLength],
    },
    { validators: amountInRange },
  );

  private readonly values = toSignal(this.form.valueChanges, {
    initialValue: this.form.getRawValue(),
  });

  protected readonly amountMinutes = computed(() => {
    const values = this.values();
    return totalMinutes(values.hours, values.minutes);
  });
  protected readonly reasonCount = computed(() => String(this.values().reason ?? '').trim().length);
  protected readonly amountInvalid = computed(() => {
    this.values();
    return this.form.hasError('amount') && (this.submitted() || this.form.dirty);
  });
  protected readonly preview = computed(() => {
    const from = this.currentBalanceSeconds();
    const sign = this.values().kind === 'Debit' ? -1 : 1;
    const to = from + sign * this.amountMinutes() * 60;
    return { from: formatSignedDuration(from), to: formatSignedDuration(to) };
  });

  private readonly firstField = viewChild.required<ElementRef<HTMLSelectElement>>('firstField');
  private readonly previousFocus =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  ngOnInit(): void {
    this.form.controls.workDate.setValue(this.today());
  }

  ngAfterViewInit(): void {
    this.firstField().nativeElement.focus();
  }

  ngOnDestroy(): void {
    this.previousFocus?.focus();
  }

  protected errorOf(name: 'workDate' | 'reason'): FieldError | null {
    const control = this.form.controls[name];
    if (name === 'workDate' && control.value && control.value > this.today()) {
      return { key: 'validation.max', params: { max: this.today() } };
    }
    return fieldError(control);
  }

  protected cancel(): void {
    if (!this.saving()) {
      this.cancelled.emit();
    }
  }

  protected submit(): void {
    this.submitted.set(true);
    this.form.markAllAsTouched();
    const values = this.form.getRawValue();
    if (this.form.invalid || values.workDate > this.today() || this.saving()) {
      return;
    }

    this.saving.set(true);
    this.saveError.set(null);
    this.hourBankService
      .createEntry(this.userId(), {
        kind: values.kind,
        minutes: this.amountMinutes(),
        workDate: values.workDate,
        reason: values.reason.trim(),
      })
      .subscribe({
        next: (entry) => {
          this.saving.set(false);
          this.saved.emit(entry);
        },
        error: (error: unknown) => {
          this.saving.set(false);
          this.saveError.set(resolveHttpErrorMessage(error, this.translate));
        },
      });
  }
}
