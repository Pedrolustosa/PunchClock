import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { Employee, EmployeeListParams, PagedEmployees } from '../../../core/models/employee.model';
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

const FORMER: Employee = { ...employee('former', ['Employee']), isActive: false };
const ANONYMIZED: Employee = {
  ...employee('gone', ['Employee']),
  fullName: 'Ex-funcionário a1b2c3',
  isActive: false,
  anonymizedAt: '2027-01-01T12:00:00Z',
};
const MIXED: PagedEmployees = {
  ...PAGE,
  items: [employee('emp1', ['Employee']), FORMER, ANONYMIZED],
  totalItems: 3,
};

interface ListPage {
  harness: RouterTestingHarness;
  list: ReturnType<typeof vi.fn>;
}

async function openList(actorRoles: UserRole[], url = '/employees'): Promise<ListPage> {
  const list = vi.fn((params: EmployeeListParams) => of(params.pageSize === 1 ? PAGE : MIXED));
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'employees', component: EmployeeListComponent }]),
      provideTranslateService({ fallbackLang: 'pt' }),
      { provide: AuthService, useValue: { currentUser: signal(makeUser(actorRoles)).asReadonly() } },
      { provide: EmployeeService, useValue: { list, managers: () => of([]) } },
    ],
  });
  usePortuguese();
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url);
  harness.detectChanges();
  return { harness, list };
}

function lastListed(list: ReturnType<typeof vi.fn>): EmployeeListParams {
  const calls = list.mock.calls
    .map(([params]) => params as EmployeeListParams)
    .filter((params) => params.pageSize !== 1);
  return calls[calls.length - 1];
}

function rowOf(harness: RouterTestingHarness, name: string): HTMLTableRowElement {
  const row = Array.from(
    harness.routeNativeElement?.querySelectorAll<HTMLTableRowElement>('tbody tr') ?? [],
  ).find((item) => item.textContent?.includes(name));
  if (!row) {
    throw new Error(`No row for ${name}`);
  }
  return row;
}

function buttonsOf(row: HTMLElement): string[] {
  return Array.from(row.querySelectorAll('a, button')).map((item) => item.textContent?.trim() ?? '');
}

describe('EmployeeListComponent anonymization', () => {
  it('offers Anonymize to an Admin only for inactive employees', async () => {
    const { harness } = await openList(['Admin']);

    expect(buttonsOf(rowOf(harness, 'Pessoa former'))).toContain('Anonimizar');
    expect(buttonsOf(rowOf(harness, 'Pessoa emp1'))).not.toContain('Anonimizar');
  });

  it('never offers Anonymize to HR', async () => {
    const { harness } = await openList(['HR']);

    expect(buttonsOf(rowOf(harness, 'Pessoa former'))).not.toContain('Anonimizar');
  });

  it('marks anonymized rows and removes their actions', async () => {
    const { harness } = await openList(['Admin']);
    const row = rowOf(harness, 'Ex-funcionário a1b2c3');

    expect(row.querySelector('.anonymized-badge')?.textContent?.trim()).toBe('Anonimizado');
    expect(buttonsOf(row)).toEqual([]);
  });

  it('opens the confirmation dialog', async () => {
    const { harness } = await openList(['Admin']);
    const button = Array.from(rowOf(harness, 'Pessoa former').querySelectorAll('button')).find(
      (item) => item.textContent?.trim() === 'Anonimizar',
    );

    button?.click();
    harness.detectChanges();

    expect(harness.routeNativeElement?.querySelector('app-anonymize-dialog')).not.toBeNull();
  });

  it('reads and writes the show anonymized filter in the query', async () => {
    const { harness, list } = await openList(['HR'], '/employees?includeAnonymized=true');
    const checkbox = harness.routeNativeElement?.querySelector<HTMLInputElement>(
      '.show-anonymized input',
    );

    expect(checkbox?.checked).toBe(true);
    expect(lastListed(list).includeAnonymized).toBe(true);

    checkbox?.click();
    await harness.fixture.whenStable();
    harness.detectChanges();

    expect(TestBed.inject(Router).url).toBe('/employees');
    expect(lastListed(list).includeAnonymized).toBe(false);
  });

  it('hides the filter from team views', async () => {
    const { harness } = await openList(['Manager']);

    expect(harness.routeNativeElement?.querySelector('.show-anonymized')).toBeNull();
  });
});
