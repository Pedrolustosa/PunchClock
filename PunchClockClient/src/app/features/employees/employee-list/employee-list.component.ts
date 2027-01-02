import { COMPANY_ROLES, hasAnyRole } from '../../../core/models/user.model';
import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule, Validators } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable, Subscription, debounceTime, distinctUntilChanged } from 'rxjs';
import {
  EMPLOYEE_STATUS_FILTERS,
  Employee,
  EmployeeListParams,
  EmployeeStatusFilter,
  ManagerOption,
  PagedEmployees,
  RegistrationStatus,
} from '../../../core/models/employee.model';
import { AuthService } from '../../../core/services/auth.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ConfirmDialogComponent } from '../../../shared/confirm-dialog/confirm-dialog.component';
import { AnonymizeDialogComponent } from '../anonymize-dialog/anonymize-dialog.component';
import { EmployeeService } from '../employee.service';

const PAGE_SIZE = 10;
const MAX_REJECT_REASON = 200;
const PENDING: RegistrationStatus = 'Pending';

type Notice = 'created' | 'activated' | 'deactivated' | 'anonymized';

const NOTICE_KEYS: Record<Notice, string> = {
  created: 'employees.form.created',
  activated: 'employees.activated',
  deactivated: 'employees.deactivated',
  anonymized: 'employees.anonymize.done',
};

function parseStatus(value: string | null): EmployeeStatusFilter {
  return EMPLOYEE_STATUS_FILTERS.includes(value as EmployeeStatusFilter)
    ? (value as EmployeeStatusFilter)
    : 'all';
}

function parseRegistration(value: string | null, allowed: boolean): RegistrationStatus | null {
  return allowed && value === PENDING ? PENDING : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function takeNotice(): Notice | null {
  const state = (window.history.state ?? {}) as { employeeNotice?: Notice };
  const notice = state.employeeNotice;
  if (!notice) {
    return null;
  }
  window.history.replaceState({ ...state, employeeNotice: null }, '');
  return notice in NOTICE_KEYS ? notice : null;
}

@Component({
  selector: 'app-employee-list',
  imports: [
    NgTemplateOutlet,
    ReactiveFormsModule,
    RouterLink,
    TranslatePipe,
    ConfirmDialogComponent,
    AnonymizeDialogComponent,
  ],
  templateUrl: './employee-list.component.html',
  styleUrl: './employee-list.component.scss',
})
export class EmployeeListComponent {
  private readonly employeeService = inject(EmployeeService);
  private readonly authService = inject(AuthService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);

  protected readonly statuses = EMPLOYEE_STATUS_FILTERS;
  protected readonly searchControl = new FormControl('', { nonNullable: true });
  protected readonly statusControl = new FormControl<EmployeeStatusFilter>('all', {
    nonNullable: true,
  });
  protected readonly managerControl = new FormControl('', { nonNullable: true });
  protected readonly anonymizedControl = new FormControl(false, { nonNullable: true });
  protected readonly managers = signal<ManagerOption[]>([]);
  protected readonly rejectReason = new FormControl('', {
    nonNullable: true,
    validators: [Validators.maxLength(MAX_REJECT_REASON)],
  });
  protected readonly maxRejectReason = MAX_REJECT_REASON;

  protected readonly params = signal<EmployeeListParams>({
    search: '',
    status: 'all',
    page: 1,
    pageSize: PAGE_SIZE,
    managerId: null,
    registrationStatus: null,
    includeAnonymized: false,
  });
  protected readonly result = signal<PagedEmployees | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly actionError = signal<string | null>(null);
  protected readonly notice = signal<string | null>(null);
  protected readonly pendingDeactivation = signal<Employee | null>(null);
  protected readonly updatingId = signal<string | null>(null);
  protected readonly pendingRejection = signal<Employee | null>(null);
  protected readonly pendingAnonymization = signal<Employee | null>(null);
  protected readonly pendingCount = signal(0);

  protected readonly currentUserId = computed(() => this.authService.currentUser()?.id ?? null);
  protected readonly isAdmin = computed(
    () => this.authService.currentUser()?.roles.includes('Admin') ?? false,
  );
  protected readonly hasCompanyScope = computed(() =>
    hasAnyRole(this.authService.currentUser(), COMPANY_ROLES),
  );
  protected readonly isTeamView = computed(() => !this.hasCompanyScope());
  protected readonly isPendingView = computed(() => this.params().registrationStatus === PENDING);
  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly listQueryParams = computed(() => this.toQueryParams(this.params()));

  private loadSubscription: Subscription | null = null;

  constructor() {
    const notice = takeNotice();
    if (notice) {
      this.notice.set(NOTICE_KEYS[notice]);
    }

    this.route.queryParamMap.pipe(takeUntilDestroyed()).subscribe((query) => {
      this.applyQuery(query);
    });

    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed())
      .subscribe((search) => {
        if (search.trim() !== this.params().search) {
          this.navigate({ search: search.trim(), page: 1 });
        }
      });

    this.statusControl.valueChanges.pipe(takeUntilDestroyed()).subscribe((status) => {
      if (status !== this.params().status) {
        this.navigate({ status, page: 1 });
      }
    });

    this.anonymizedControl.valueChanges.pipe(takeUntilDestroyed()).subscribe((include) => {
      if (include !== this.params().includeAnonymized) {
        this.navigate({ includeAnonymized: include, page: 1 });
      }
    });

    this.managerControl.valueChanges.pipe(takeUntilDestroyed()).subscribe((managerId) => {
      if ((managerId || null) !== this.params().managerId) {
        this.navigate({ managerId: managerId || null, page: 1 });
      }
    });

    if (this.hasCompanyScope()) {
      this.loadPendingCount();
      this.employeeService
        .managers()
        .pipe(takeUntilDestroyed())
        .subscribe({ next: (managers) => this.managers.set(managers) });
    }
  }

  protected loadEmployees(): void {
    this.loadSubscription?.unsubscribe();
    this.loading.set(true);
    this.loadError.set(null);

    this.loadSubscription = this.employeeService.list(this.params()).subscribe({
      next: (result) => {
        this.result.set(result);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected showView(pending: boolean): void {
    if (pending !== this.isPendingView()) {
      this.navigate({
        registrationStatus: pending ? PENDING : null,
        status: 'all',
        managerId: null,
        includeAnonymized: false,
        page: 1,
      });
    }
  }

  protected isAnonymized(employee: Employee): boolean {
    return Boolean(employee.anonymizedAt);
  }

  protected canAnonymize(employee: Employee): boolean {
    return (
      this.isAdmin() &&
      this.isApproved(employee) &&
      !employee.isActive &&
      !this.isAnonymized(employee) &&
      employee.id !== this.currentUserId()
    );
  }

  protected askAnonymization(employee: Employee): void {
    this.actionError.set(null);
    this.notice.set(null);
    this.pendingAnonymization.set(employee);
  }

  protected closeAnonymization(done: boolean): void {
    this.pendingAnonymization.set(null);
    if (done) {
      this.notice.set(NOTICE_KEYS.anonymized);
      this.loadEmployees();
    }
  }

  protected isApproved(employee: Employee): boolean {
    return !employee.registrationStatus || employee.registrationStatus === 'Approved';
  }

  protected approve(employee: Employee): void {
    this.decide(employee, this.employeeService.approve(employee.id));
  }

  protected askRejection(employee: Employee): void {
    this.actionError.set(null);
    this.rejectReason.reset('');
    this.pendingRejection.set(employee);
  }

  protected cancelRejection(): void {
    this.pendingRejection.set(null);
  }

  protected confirmRejection(): void {
    const employee = this.pendingRejection();
    if (!employee || this.rejectReason.invalid) {
      return;
    }
    const reason = this.rejectReason.value.trim() || null;
    this.decide(employee, this.employeeService.reject(employee.id, reason));
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected askDeactivation(employee: Employee): void {
    this.actionError.set(null);
    this.pendingDeactivation.set(employee);
  }

  protected cancelDeactivation(): void {
    this.pendingDeactivation.set(null);
  }

  protected confirmDeactivation(): void {
    const employee = this.pendingDeactivation();
    if (employee) {
      this.changeActive(employee, false);
    }
  }

  protected activate(employee: Employee): void {
    this.changeActive(employee, true);
  }

  protected deactivateMessage(employee: Employee): string {
    return this.translate.instant('employees.deactivateConfirm.message', {
      name: employee.fullName,
    }) as string;
  }

  private decide(employee: Employee, request: Observable<Employee>): void {
    this.updatingId.set(employee.id);
    this.actionError.set(null);
    this.notice.set(null);

    request.subscribe({
      next: () => {
        this.updatingId.set(null);
        this.pendingRejection.set(null);
        this.loadEmployees();
        this.loadPendingCount();
      },
      error: (error: unknown) => {
        this.updatingId.set(null);
        this.pendingRejection.set(null);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private loadPendingCount(): void {
    this.employeeService
      .list({ search: '', status: 'all', page: 1, pageSize: 1, registrationStatus: PENDING })
      .subscribe({
        next: (result) => this.pendingCount.set(result.totalItems),
        error: () => this.pendingCount.set(0),
      });
  }

  private changeActive(employee: Employee, isActive: boolean): void {
    this.updatingId.set(employee.id);
    this.actionError.set(null);
    this.notice.set(null);

    this.employeeService.setActive(employee.id, isActive).subscribe({
      next: () => {
        this.updatingId.set(null);
        this.pendingDeactivation.set(null);
        this.notice.set(isActive ? NOTICE_KEYS.activated : NOTICE_KEYS.deactivated);
        this.loadEmployees();
      },
      error: (error: unknown) => {
        this.updatingId.set(null);
        this.pendingDeactivation.set(null);
        this.actionError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private applyQuery(query: ParamMap): void {
    const params: EmployeeListParams = {
      search: (query.get('search') ?? '').trim(),
      status: parseStatus(query.get('status')),
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
      managerId: this.hasCompanyScope() ? query.get('managerId') || null : null,
      registrationStatus: parseRegistration(
        query.get('registrationStatus'),
        this.hasCompanyScope(),
      ),
      includeAnonymized: this.hasCompanyScope() && query.get('includeAnonymized') === 'true',
    };
    this.params.set(params);
    if (this.searchControl.value.trim() !== params.search) {
      this.searchControl.setValue(params.search, { emitEvent: false });
    }
    this.statusControl.setValue(params.status, { emitEvent: false });
    this.managerControl.setValue(params.managerId ?? '', { emitEvent: false });
    this.anonymizedControl.setValue(params.includeAnonymized ?? false, { emitEvent: false });
    this.loadEmployees();
  }

  private navigate(changes: Partial<EmployeeListParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: this.toQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }

  private toQueryParams(params: EmployeeListParams): Record<string, string | number | null> {
    return {
      search: params.search || null,
      status: params.status === 'all' ? null : params.status,
      page: params.page === 1 ? null : params.page,
      managerId: params.managerId || null,
      registrationStatus: params.registrationStatus || null,
      includeAnonymized: params.includeAnonymized ? 'true' : null,
    };
  }
}
