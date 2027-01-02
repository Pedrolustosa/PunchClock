import { HttpErrorResponse } from '@angular/common/http';
import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  computed,
  inject,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import {
  ANONYMIZATION_REASONS,
  AnonymizationReason,
  AnonymizationResult,
  Employee,
} from '../../../core/models/employee.model';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { EmployeeService } from '../employee.service';

const RETENTION_CODE = 'user.anonymization_retention';
const DATA_SUBJECT_REQUEST: AnonymizationReason = 'DataSubjectRequest';

let nextDialogId = 0;

interface TableRows {
  table: string;
  rows: number;
}

function isRetentionConflict(error: unknown): boolean {
  if (!(error instanceof HttpErrorResponse) || error.status !== 409) {
    return false;
  }
  const body: unknown = error.error;
  return (
    body !== null && typeof body === 'object' && (body as { code?: unknown }).code === RETENTION_CODE
  );
}

@Component({
  selector: 'app-anonymize-dialog',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './anonymize-dialog.component.html',
  styleUrl: './anonymize-dialog.component.scss',
  host: { '(document:keydown.escape)': 'close()' },
})
export class AnonymizeDialogComponent implements AfterViewInit, OnDestroy {
  private readonly employeeService = inject(EmployeeService);
  private readonly translate = inject(TranslateService);

  readonly employee = input.required<Employee>();
  readonly closed = output<boolean>();

  protected readonly reasons = ANONYMIZATION_REASONS;
  protected readonly titleId = `anonymize-dialog-title-${nextDialogId}`;
  protected readonly warningId = `anonymize-dialog-warning-${nextDialogId++}`;
  protected readonly reasonControl = new FormControl<AnonymizationReason | ''>('', {
    nonNullable: true,
  });
  protected readonly confirmationControl = new FormControl('', { nonNullable: true });
  protected readonly overrideControl = new FormControl(false, { nonNullable: true });

  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly retentionBlocked = signal(false);
  protected readonly result = signal<AnonymizationResult | null>(null);

  private readonly reason = toSignal(this.reasonControl.valueChanges, { initialValue: '' });
  private readonly confirmation = toSignal(this.confirmationControl.valueChanges, {
    initialValue: '',
  });

  protected readonly showOverride = computed(
    () => this.retentionBlocked() && this.reason() === DATA_SUBJECT_REQUEST,
  );
  protected readonly tableRows = computed<TableRows[]>(() =>
    Object.entries(this.result()?.tables ?? {})
      .map(([table, rows]) => ({ table, rows }))
      .sort((left, right) => left.table.localeCompare(right.table)),
  );

  private readonly reasonSelect = viewChild<ElementRef<HTMLSelectElement>>('reasonSelect');
  private readonly previousFocus =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  protected word(): string {
    return this.translate.instant('employees.anonymize.word') as string;
  }

  protected canConfirm(): boolean {
    return !this.busy() && this.reason() !== '' && this.confirmation().trim() === this.word();
  }

  ngAfterViewInit(): void {
    this.reasonSelect()?.nativeElement.focus();
  }

  ngOnDestroy(): void {
    this.previousFocus?.focus();
  }

  protected confirm(): void {
    const reason = this.reasonControl.value;
    if (!this.canConfirm() || reason === '') {
      return;
    }
    this.busy.set(true);
    this.error.set(null);
    this.employeeService
      .anonymize(this.employee().id, {
        reasonCode: reason,
        overrideRetention: this.showOverride() && this.overrideControl.value,
      })
      .subscribe({
        next: (result) => {
          this.busy.set(false);
          this.result.set(result);
        },
        error: (error: unknown) => {
          this.busy.set(false);
          if (isRetentionConflict(error)) {
            this.retentionBlocked.set(true);
          }
          this.error.set(resolveHttpErrorMessage(error, this.translate));
        },
      });
  }

  protected close(): void {
    if (!this.busy()) {
      this.closed.emit(this.result() !== null);
    }
  }
}
