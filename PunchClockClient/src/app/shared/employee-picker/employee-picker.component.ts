import { Component, computed, inject, input, output, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { TranslatePipe } from '@ngx-translate/core';
import { Employee } from '../../core/models/employee.model';
import { AuthService } from '../../core/services/auth.service';
import { EmployeeService } from '../../features/employees/employee.service';

const PICKER_PAGE_SIZE = 100;

interface PickerOption {
  id: string;
  label: string;
  isActive: boolean;
}

function labelOf(employee: Pick<Employee, 'fullName' | 'email'>): string {
  return employee.email ? `${employee.fullName} — ${employee.email}` : employee.fullName;
}

@Component({
  selector: 'app-employee-picker',
  imports: [TranslatePipe],
  templateUrl: './employee-picker.component.html',
  styleUrl: './employee-picker.component.scss',
})
export class EmployeePickerComponent {
  readonly inputId = input.required<string>();
  readonly label = input.required<string>();
  readonly selectedUserId = input.required<string>();
  readonly selectedName = input<string | null>(null);
  readonly selectedChange = output<string | null>();

  private readonly employeeService = inject(EmployeeService);
  private readonly authService = inject(AuthService);
  private readonly employees = signal<Employee[]>([]);

  protected readonly currentUserId = computed(() => this.authService.currentUser()?.id ?? '');
  protected readonly options = computed<PickerOption[]>(() => {
    const me = this.currentUserId();
    const options = this.employees()
      .filter((employee) => employee.id !== me)
      .map((employee) => ({
        id: employee.id,
        label: labelOf(employee),
        isActive: employee.isActive,
      }));
    const selected = this.selectedUserId();
    const name = this.selectedName();
    if (selected && selected !== me && name && !options.some((option) => option.id === selected)) {
      options.push({ id: selected, label: name, isActive: true });
    }
    return options;
  });

  constructor() {
    this.employeeService
      .list({ search: '', status: 'all', page: 1, pageSize: PICKER_PAGE_SIZE })
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (page) => this.employees.set(page.items),
        error: () => this.employees.set([]),
      });
  }

  protected onChange(event: Event): void {
    const userId = (event.target as HTMLSelectElement).value;
    this.selectedChange.emit(userId === this.currentUserId() ? null : userId);
  }
}
