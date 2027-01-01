import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { Employee, PagedEmployees } from '../../../core/models/employee.model';
import { UserRole } from '../../../core/models/user.model';
import { AuthService } from '../../../core/services/auth.service';
import { usePortuguese } from '../../../../testing/i18n';
import { makeUser } from '../../../../testing/users';
import { EmployeeService } from '../employee.service';
import { EmployeeListComponent } from './employee-list.component';

function employee(id: string, roles: UserRole[]): Employee {
  return {
    id,
    fullName: `Pessoa ${id}`,
    email: `${id}@punchclock.dev`,
    phoneNumber: null,
    roles,
    isActive: true,
    registrationNumber: null,
    jobTitle: null,
    department: null,
    createdAt: '2026-01-10T12:00:00Z',
    managerId: null,
    managerName: null,
    registrationStatus: 'Approved',
  };
}

const PAGE: PagedEmployees = {
  items: [employee('admin1', ['Admin', 'Employee']), employee('emp1', ['Employee'])],
  page: 1,
  pageSize: 20,
  totalItems: 2,
  totalPages: 1,
};

async function editedIds(actorRoles: UserRole[]): Promise<string[]> {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'employees', component: EmployeeListComponent }]),
      provideTranslateService({ fallbackLang: 'pt' }),
      { provide: AuthService, useValue: { currentUser: signal(makeUser(actorRoles)).asReadonly() } },
      { provide: EmployeeService, useValue: { list: () => of(PAGE), managers: () => of([]) } },
    ],
  });
  usePortuguese();
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl('/employees');
  harness.detectChanges();
  const links = Array.from(
    harness.routeNativeElement?.querySelectorAll<HTMLAnchorElement>('a') ?? [],
  ).filter((link) => link.textContent?.trim() === 'Editar');
  return [...new Set(links.map((link) => link.getAttribute('href')?.split('?')[0] ?? ''))];
}

describe('EmployeeListComponent', () => {
  it('lets an Admin edit everyone', async () => {
    expect(await editedIds(['Admin'])).toEqual(['/employees/admin1', '/employees/emp1']);
  });

  it('hides the edit button of an Admin from HR', async () => {
    expect(await editedIds(['HR'])).toEqual(['/employees/emp1']);
  });
});
