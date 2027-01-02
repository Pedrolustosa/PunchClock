import { HttpErrorResponse } from '@angular/common/http';
import { Component, OnInit, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import {
  AbstractControl,
  FormControl,
  FormGroup,
  NonNullableFormBuilder,
  ReactiveFormsModule,
  ValidationErrors,
  Validators,
} from '@angular/forms';
import { ActivatedRoute, Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Observable, forkJoin, map, of } from 'rxjs';
import { ProblemDetails } from '../../../core/models/auth.model';
import {
  Employee,
  ManagerOption,
  UpdateEmployeePayload,
} from '../../../core/models/employee.model';
import { EMPLOYEE_ROLES, UserRole, hasAnyRole } from '../../../core/models/user.model';
import { AuthService } from '../../../core/services/auth.service';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage, translatedErrorMessage } from '../../../core/utils/http-error';
import { matchesSibling, passwordStrength } from '../../../core/validators/password.validators';
import { EmployeeService } from '../employee.service';

type EmployeeField =
  | 'fullName'
  | 'email'
  | 'password'
  | 'confirmPassword'
  | 'registrationNumber'
  | 'jobTitle'
  | 'department';

const REGISTRATION_PATTERN = /^[A-Za-z0-9-]+$/;

const CUSTOM_ERRORS: Record<string, string> = {
  registrationInvalid: 'employees.form.registrationInvalid',
  emailTaken: 'employees.form.emailTaken',
  registrationTaken: 'employees.form.registrationTaken',
};

const CONFLICT_ERRORS: Partial<Record<string, { field: EmployeeField; error: string }>> = {
  email: { field: 'email', error: 'emailTaken' },
  registrationNumber: { field: 'registrationNumber', error: 'registrationTaken' },
};

function registrationNumber(control: AbstractControl): ValidationErrors | null {
  const value = (control.value as string | null)?.trim();
  return !value || REGISTRATION_PATTERN.test(value) ? null : { registrationInvalid: true };
}

function atLeastOneRole(group: AbstractControl): ValidationErrors | null {
  const values = Object.values((group as FormGroup).controls).map((control) => control.value);
  return values.some(Boolean) ? null : { minRoles: true };
}

function forbiddenDetail(error: unknown): string | null {
  if (!(error instanceof HttpErrorResponse) || error.status !== 403) {
    return null;
  }
  return (error.error as ProblemDetails | null)?.detail ?? null;
}

function optionalText(value: string): string | null {
  return value.trim() || null;
}

@Component({
  selector: 'app-employee-form',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe],
  templateUrl: './employee-form.component.html',
  styleUrl: './employee-form.component.scss',
})
export class EmployeeFormComponent implements OnInit {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly employeeService = inject(EmployeeService);
  private readonly authService = inject(AuthService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly employeeId = this.route.snapshot.paramMap.get('id');

  protected readonly isCreate = this.employeeId === null;
  protected readonly listQueryParams = this.route.snapshot.queryParams;
  protected readonly availableRoles = signal<UserRole[]>([]);
  protected readonly adminProtected = signal(false);
  private readonly canManageAdmins = computed(() =>
    hasAnyRole(this.authService.currentUser(), ['Admin']),
  );
  private readonly managers = signal<ManagerOption[]>([]);
  protected readonly managerOptions = computed(() =>
    this.managers().filter((manager) => manager.id !== this.employeeId),
  );
  protected readonly employee = signal<Employee | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly saving = signal(false);
  protected readonly saveError = signal<string | null>(null);
  protected readonly saveSuccess = signal(false);

  protected readonly roles = new FormGroup<Record<string, FormControl<boolean>>>(
    {},
    { validators: [atLeastOneRole] },
  );

  protected readonly form = this.formBuilder.group({
    fullName: ['', [Validators.required, Validators.maxLength(150)]],
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required, Validators.minLength(8), passwordStrength]],
    confirmPassword: ['', [Validators.required, matchesSibling('password')]],
    registrationNumber: ['', [Validators.maxLength(20), registrationNumber]],
    jobTitle: ['', [Validators.maxLength(80)]],
    department: ['', [Validators.maxLength(80)]],
    managerId: [''],
    roles: this.roles,
  });

  constructor() {
    if (!this.isCreate) {
      this.form.controls.password.disable();
      this.form.controls.confirmPassword.disable();
    }

    this.form.controls.password.valueChanges
      .pipe(takeUntilDestroyed())
      .subscribe(() => this.form.controls.confirmPassword.updateValueAndValidity());

    this.form.valueChanges.pipe(takeUntilDestroyed()).subscribe(() => {
      if (this.form.dirty) {
        this.saveSuccess.set(false);
      }
    });
  }

  ngOnInit(): void {
    this.load();
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);

    const employee$: Observable<Employee | null> = this.employeeId
      ? this.employeeService.get(this.employeeId)
      : of(null);
    const roles$ = this.employeeService
      .listRoles()
      .pipe(
        map((roles) => EMPLOYEE_ROLES.filter((role) => roles.some((item) => item.name === role))),
      );

    forkJoin({
      employee: employee$,
      roles: roles$,
      managers: this.employeeService.managers(),
    }).subscribe({
      next: ({ employee, roles, managers }) => {
        this.managers.set(this.withCurrentManager(managers, employee));
        const isAdminTarget = employee?.roles.includes('Admin') ?? false;
        this.adminProtected.set(isAdminTarget && !this.canManageAdmins());
        this.setupRoles(
          this.canManageAdmins() || isAdminTarget ? roles : roles.filter((role) => role !== 'Admin'),
          employee?.roles ?? ['Employee'],
        );
        if (employee) {
          this.applyEmployee(employee);
        }
        if (this.adminProtected()) {
          this.form.disable({ emitEvent: false });
        }
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  protected errorOf(name: EmployeeField): FieldError | null {
    const control = this.form.controls[name];
    const own = fieldError(control);
    if (own || !control.errors || !(control.touched || control.dirty)) {
      return own;
    }
    const custom = Object.keys(CUSTOM_ERRORS).find((key) => control.hasError(key));
    return custom ? { key: CUSTOM_ERRORS[custom] } : null;
  }

  protected rolesError(): FieldError | null {
    return this.roles.hasError('minRoles') && (this.roles.touched || this.roles.dirty)
      ? { key: 'employees.form.minRoles' }
      : null;
  }

  protected submit(): void {
    if (this.adminProtected()) {
      return;
    }
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const value = this.form.getRawValue();
    const payload: UpdateEmployeePayload = {
      fullName: value.fullName.trim(),
      email: value.email.trim(),
      roles: this.availableRoles().filter((role) => value.roles[role]),
      registrationNumber: optionalText(value.registrationNumber)?.toUpperCase() ?? null,
      jobTitle: optionalText(value.jobTitle),
      department: optionalText(value.department),
      managerId: value.managerId || null,
    };

    this.saving.set(true);
    this.saveError.set(null);
    this.saveSuccess.set(false);

    const request$ = this.employeeId
      ? this.employeeService.update(this.employeeId, payload)
      : this.employeeService.create({ ...payload, password: value.password });

    request$.subscribe({
      next: (employee) => {
        this.saving.set(false);
        if (this.isCreate) {
          void this.router.navigate(['/employees'], {
            queryParams: this.listQueryParams,
            state: { employeeNotice: 'created' },
          });
          return;
        }
        this.applyEmployee(employee);
        this.saveSuccess.set(true);
      },
      error: (error: unknown) => {
        this.saving.set(false);
        if (!this.applyConflict(error)) {
          this.saveError.set(
            translatedErrorMessage(error, this.translate) ??
              forbiddenDetail(error) ??
              resolveHttpErrorMessage(error, this.translate),
          );
        }
      },
    });
  }

  private applyConflict(error: unknown): boolean {
    if (!(error instanceof HttpErrorResponse) || error.status !== 409) {
      return false;
    }
    const field = (error.error as ProblemDetails | null)?.errors?.[0]?.field;
    const conflict = field ? CONFLICT_ERRORS[field] : undefined;
    if (!conflict) {
      return false;
    }
    const control = this.form.controls[conflict.field];
    control.setErrors({ ...control.errors, [conflict.error]: true });
    control.markAsTouched();
    return true;
  }

  private withCurrentManager(managers: ManagerOption[], employee: Employee | null): ManagerOption[] {
    if (
      !employee?.managerId ||
      !employee.managerName ||
      managers.some((manager) => manager.id === employee.managerId)
    ) {
      return managers;
    }
    return [...managers, { id: employee.managerId, fullName: employee.managerName, email: '' }];
  }

  private setupRoles(roles: UserRole[], selected: UserRole[]): void {
    this.availableRoles.set(roles);
    for (const role of roles) {
      this.roles.setControl(
        role,
        new FormControl(selected.includes(role), { nonNullable: true }),
        { emitEvent: false },
      );
    }
    this.roles.updateValueAndValidity();
  }

  private applyEmployee(employee: Employee): void {
    this.employee.set(employee);
    this.form.patchValue({
      fullName: employee.fullName,
      email: employee.email,
      registrationNumber: employee.registrationNumber ?? '',
      jobTitle: employee.jobTitle ?? '',
      department: employee.department ?? '',
      managerId: employee.managerId ?? '',
      roles: Object.fromEntries(
        this.availableRoles().map((role) => [role, employee.roles.includes(role)]),
      ),
    });
    this.form.markAsPristine();
    this.form.markAsUntouched();
  }
}
