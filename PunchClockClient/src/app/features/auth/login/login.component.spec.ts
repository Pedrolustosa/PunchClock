import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';
import en from '../../../../../public/i18n/en.json';
import { Observable, of, throwError } from 'rxjs';
import { AuthResponse, LoginRequest } from '../../../core/models/auth.model';
import { AuthService } from '../../../core/services/auth.service';
import { buttonByText, textOf, typeInto } from '../../../../testing/dom';
import { usePortuguese } from '../../../../testing/i18n';
import { makeSession } from '../../../../testing/users';
import { LoginComponent } from './login.component';

interface Rendered {
  fixture: ComponentFixture<LoginComponent>;
  login: ReturnType<typeof vi.fn<(request: LoginRequest) => Observable<AuthResponse>>>;
  router: Router;
}

async function render(answer: () => Observable<AuthResponse>): Promise<Rendered> {
  const login = vi.fn<(request: LoginRequest) => Observable<AuthResponse>>(() => answer());
  TestBed.configureTestingModule({
    imports: [LoginComponent],
    providers: [
      provideRouter([{ path: 'dashboard', children: [] }]),
      provideTranslateService({ fallbackLang: 'pt' }),
      { provide: AuthService, useValue: { login, registrationEnabled: () => of(false) } },
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(LoginComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  return { fixture, login, router: TestBed.inject(Router) };
}

async function submit(fixture: ComponentFixture<LoginComponent>, email: string, password: string) {
  typeInto(fixture, '#email', email);
  typeInto(fixture, '#password', password);
  buttonByText(fixture, 'Entrar').click();
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
}

function failure(status: number, error: object | null = null, retryAfter?: string) {
  const headers = retryAfter ? new HttpHeaders({ 'Retry-After': retryAfter }) : new HttpHeaders();
  return () => throwError(() => new HttpErrorResponse({ status, error, headers }));
}

describe('LoginComponent', () => {
  it('shows the field errors and sends nothing when the form is invalid', async () => {
    const { fixture, login } = await render(() => of(makeSession('token')));

    buttonByText(fixture, 'Entrar').click();
    fixture.detectChanges();
    expect(textOf(fixture).match(/Este campo é obrigatório\./g)).toHaveLength(2);

    await submit(fixture, 'not-an-email', 'Secret123');
    expect(textOf(fixture)).toContain('Informe um e-mail válido.');
    expect(login).not.toHaveBeenCalled();
  });

  it('sends the credentials and goes to the dashboard', async () => {
    const { fixture, login, router } = await render(() => of(makeSession('token')));

    await submit(fixture, 'ana@punchclock.dev', 'Secret123');

    expect(login).toHaveBeenCalledWith({ email: 'ana@punchclock.dev', password: 'Secret123' });
    expect(router.url).toBe('/dashboard');
  });

  it('shows invalid credentials on 401 and lets the user try again', async () => {
    const { fixture, router } = await render(failure(401));

    await submit(fixture, 'ana@punchclock.dev', 'wrong');

    expect(fixture.nativeElement.querySelector('[role="alert"]')?.textContent).toContain(
      'E-mail ou senha inválidos.',
    );
    expect(buttonByText(fixture, 'Entrar').disabled).toBe(false);
    expect(router.url).toBe('/');
  });

  it('shows the reason sent by the server on 403', async () => {
    const { fixture } = await render(failure(403, { detail: 'Seu cadastro aguarda aprovação.' }));

    await submit(fixture, 'ana@punchclock.dev', 'Secret123');

    expect(textOf(fixture)).toContain('Seu cadastro aguarda aprovação.');
  });

  it('asks the user to wait on 429', async () => {
    const { fixture } = await render(failure(429));

    await submit(fixture, 'ana@punchclock.dev', 'Secret123');

    expect(textOf(fixture)).toContain('Muitas tentativas em pouco tempo. Aguarde alguns minutos');
  });

  it('tells how many minutes to wait when the server sends Retry-After', async () => {
    const { fixture } = await render(failure(429, null, '899'));

    await submit(fixture, 'ana@punchclock.dev', 'Secret123');

    expect(textOf(fixture)).toContain('Muitas tentativas. Tente novamente em 15 min.');
  });

  it('tells the waiting time in English too', async () => {
    const { fixture } = await render(failure(429, null, '60'));
    const translate = TestBed.inject(TranslateService);
    translate.setTranslation('en', en);
    translate.use('en');
    fixture.detectChanges();

    typeInto(fixture, '#email', 'ana@punchclock.dev');
    typeInto(fixture, '#password', 'Secret123');
    (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('button[type="submit"]')?.click();
    fixture.detectChanges();
    await fixture.whenStable();
    fixture.detectChanges();

    expect(textOf(fixture)).toContain('Too many attempts. Try again in 1 min.');
  });
});
