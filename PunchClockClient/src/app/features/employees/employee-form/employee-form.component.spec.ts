import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { Employee } from '../../../core/models/employee.model';
import { UserRole } from '../../../core/models/user.model';
import { AuthService } from '../../../core/services/auth.service';
import { buttonByText, textOf, typeInto } from '../../../../testing/dom';
import { usePortuguese } from '../../../../testing/i18n';
import { makeUser } from '../../../../testing/users';
import { EmployeeFormComponent } from './employee-form.component';

const API = `${environment.apiUrl}/api`;
const ALL_ROLES: UserRole[] = ['Admin', 'HR', 'SeniorManager', 'Manager', 'Employee'];

function employee(overrides: Partial<Employee> = {}): Employee {
  return {
    id: 'e1',
    fullName: 'Bruno Lima',
    email: 'bruno@punchclock.dev',
    phoneNumber: null,
    roles: ['Employee'],
    isActive: true,
    registrationNumber: 'RH-010',
    jobTitle: 'Analista',
    department: 'Financeiro',
    createdAt: '2026-01-10T12:00:00Z',
    managerId: null,
    managerName: null,
    registrationStatus: 'Approved',
    ...overrides,
  };
}

async function render(url: string, actorRoles: UserRole[], target: Employee | null = null) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'employees', children: [] },
        { path: 'employees/new', component: EmployeeFormComponent },
        { path: 'employees/:id', component: EmployeeFormComponent },
      ]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTranslateService({ fallbackLang: 'pt' }),
      { provide: AuthService, useValue: { currentUser: signal(makeUser(actorRoles)).asReadonly() } },
    ],
  });
  usePortuguese();
  const http = TestBed.inject(HttpTestingController);
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url);
  if (target) {
    http.expectOne(`${API}/employees/${target.id}`).flush(target);
  }
  http.expectOne(`${API}/roles`).flush(ALL_ROLES.map((name, index) => ({ id: `r${index}`, name })));
  http.expectOne(`${API}/employees/managers`).flush({ items: [{ id: 'm1', fullName: 'Gil Gestor', email: 'gil@punchclock.dev' }] });
  harness.detectChanges();
  return { harness, http, router: TestBed.inject(Router) };
}

function roleLabels(harness: RouterTestingHarness): string[] {
  return Array.from(
    harness.routeNativeElement?.querySelectorAll('fieldset label') ?? [],
    (label) => label.textContent?.trim() ?? '',
  );
}

function fillCreate(harness: RouterTestingHarness, password = 'Secret123', confirm = password): void {
  typeInto(harness.fixture, '#fullName', '  Carla Dias ');
  typeInto(harness.fixture, '#email', 'carla@punchclock.dev');
  typeInto(harness.fixture, '#password', password);
  typeInto(harness.fixture, '#confirmPassword', confirm);
  typeInto(harness.fixture, '#registrationNumber', 'fin-007');
  harness.detectChanges();
}

function save(harness: RouterTestingHarness): void {
  buttonByText(harness.fixture, 'Salvar').click();
  harness.detectChanges();
}

describe('EmployeeFormComponent', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('validates the email and the password before sending', async () => {
    const { harness } = await render('/employees/new', ['Admin']);

    typeInto(harness.fixture, '#email', 'carla');
    typeInto(harness.fixture, '#password', 'weakpass');
    typeInto(harness.fixture, '#confirmPassword', 'other');
    save(harness);

    const text = textOf(harness.fixture);
    expect(text).toContain('Informe um e-mail válido.');
    expect(text).toContain('Inclua pelo menos uma letra maiúscula.');
    expect(text).toContain('As senhas não coincidem.');
    expect(text).toContain('Este campo é obrigatório.');
  });

  it('refuses a short password', async () => {
    const { harness } = await render('/employees/new', ['Admin']);

    fillCreate(harness, 'Ab1', 'Ab1');
    save(harness);

    expect(textOf(harness.fixture)).toContain('Deve ter pelo menos 8 caracteres.');
  });

  it('creates the employee and goes back to the list', async () => {
    const { harness, http, router } = await render('/employees/new', ['Admin']);

    fillCreate(harness);
    save(harness);
    const request = http.expectOne({ method: 'POST', url: `${API}/employees` });
    expect(request.request.body).toEqual({
      fullName: 'Carla Dias',
      email: 'carla@punchclock.dev',
      password: 'Secret123',
      roles: ['Employee'],
      registrationNumber: 'FIN-007',
      jobTitle: null,
      department: null,
      managerId: null,
    });
    request.flush(employee({ id: 'e9' }));
    await harness.fixture.whenStable();

    expect(router.url).toBe('/employees');
  });

  it('edits the employee without a password field', async () => {
    const target = employee();
    const { harness, http } = await render('/employees/e1', ['Admin'], target);

    expect(harness.routeNativeElement?.querySelector<HTMLInputElement>('#email')?.value).toBe(
      'bruno@punchclock.dev',
    );
    typeInto(harness.fixture, '#jobTitle', 'Coordenador');
    save(harness);
    const request = http.expectOne({ method: 'PUT', url: `${API}/employees/e1` });
    expect(request.request.body).toMatchObject({ jobTitle: 'Coordenador', roles: ['Employee'] });
    expect(request.request.body).not.toHaveProperty('password');
    request.flush(employee({ jobTitle: 'Coordenador' }));
    harness.detectChanges();

    expect(textOf(harness.fixture)).toContain('Funcionário atualizado com sucesso.');
  });

  it('marks the taken email on 409', async () => {
    const { harness, http } = await render('/employees/new', ['Admin']);

    fillCreate(harness);
    save(harness);
    http
      .expectOne(`${API}/employees`)
      .flush({ errors: [{ field: 'email', message: 'Taken' }] }, { status: 409, statusText: 'Conflict' });
    harness.detectChanges();

    expect(textOf(harness.fixture)).toContain('Este e-mail já está em uso.');
    expect(harness.routeNativeElement?.querySelector('[role="alert"]')).toBeNull();
  });

  it('shows the validation message sent with 422', async () => {
    const { harness, http } = await render('/employees/new', ['Admin']);

    fillCreate(harness);
    save(harness);
    http.expectOne(`${API}/employees`).flush(
      { errors: [{ field: 'managerId', message: 'O gestor informado não está ativo.' }] },
      { status: 422, statusText: 'Unprocessable Entity' },
    );
    harness.detectChanges();

    expect(harness.routeNativeElement?.querySelector('[role="alert"]')?.textContent).toContain(
      'O gestor informado não está ativo.',
    );
  });

  it('offers the Admin role only to an Admin', async () => {
    const admin = await render('/employees/new', ['Admin']);
    expect(roleLabels(admin.harness)).toContain('Administrador');
    TestBed.resetTestingModule();

    const hr = await render('/employees/new', ['HR']);
    expect(roleLabels(hr.harness)).not.toContain('Administrador');
    expect(roleLabels(hr.harness)).toContain('RH');
  });

  it('keeps an Admin read only for HR', async () => {
    const { harness } = await render('/employees/e1', ['HR'], employee({ roles: ['Admin', 'Employee'] }));

    expect(textOf(harness.fixture)).toContain('Somente um administrador pode alterar este usuário.');
    expect(harness.routeNativeElement?.querySelector('button[type="submit"]')).toBeNull();
    expect(harness.routeNativeElement?.querySelector<HTMLInputElement>('#email')?.disabled).toBe(true);
  });
});
