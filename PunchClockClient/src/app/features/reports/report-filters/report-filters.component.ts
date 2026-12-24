import { Component, computed, effect, inject, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { TranslatePipe } from '@ngx-translate/core';
import { debounceTime, distinctUntilChanged } from 'rxjs';
import { EMPLOYEE_STATUS_FILTERS, EmployeeStatusFilter } from '../../../core/models/employee.model';
import { ReportFilterValue } from '../../../core/models/report.model';
import { ReportService } from '../report.service';
import { EMPTY_FILTERS } from '../report-query';

@Component({
  selector: 'app-report-filters',
  imports: [ReactiveFormsModule, TranslatePipe],
  templateUrl: './report-filters.component.html',
  styleUrl: './report-filters.component.scss',
})
export class ReportFiltersComponent {
  readonly value = input.required<ReportFilterValue>();
  readonly changed = output<ReportFilterValue>();

  private readonly reportService = inject(ReportService);

  protected readonly statuses = EMPLOYEE_STATUS_FILTERS;
  protected readonly searchControl = new FormControl('', { nonNullable: true });
  protected readonly departments = signal<string[]>([]);
  protected readonly options = computed(() => {
    const selected = this.value().department;
    const known = this.departments();
    return selected && !known.some((name) => name.toLowerCase() === selected.toLowerCase())
      ? [...known, selected]
      : known;
  });
  protected readonly hasFilters = computed(() => {
    const value = this.value();
    return value.status !== 'all' || value.department !== null || value.search !== '';
  });

  constructor() {
    this.reportService
      .filters()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (filters) => this.departments.set(filters.departments),
        error: () => this.departments.set([]),
      });

    effect(() => {
      const search = this.value().search;
      if (this.searchControl.value.trim() !== search) {
        this.searchControl.setValue(search, { emitEvent: false });
      }
    });

    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed())
      .subscribe((search) => {
        if (search.trim() !== this.value().search) {
          this.changed.emit({ ...this.value(), search: search.trim() });
        }
      });
  }

  protected isSelected(name: string): boolean {
    return (this.value().department ?? '').toLowerCase() === name.toLowerCase();
  }

  protected onDepartmentChange(event: Event): void {
    const department = (event.target as HTMLSelectElement).value || null;
    this.changed.emit({ ...this.value(), department });
  }

  protected onStatusChange(event: Event): void {
    const status = (event.target as HTMLSelectElement).value as EmployeeStatusFilter;
    this.changed.emit({ ...this.value(), status });
  }

  protected clear(): void {
    this.searchControl.setValue('', { emitEvent: false });
    this.changed.emit(EMPTY_FILTERS);
  }
}
