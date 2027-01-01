import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import en from '../../../../../public/i18n/en.json';
import pt from '../../../../../public/i18n/pt.json';
import { AuditLog } from '../../../core/models/audit.model';
import { AuditService } from '../audit.service';
import { AuditLogListComponent } from './audit-log-list.component';

const NEW_ACTIONS = [
  'Auth.LoginSucceeded',
  'Auth.LoginFailed',
  'Auth.LoggedOut',
  'Auth.RefreshReuseDetected',
  'Profile.Updated',
  'Profile.PasswordChanged',
];
const REASONS = ['InvalidCredentials', 'Inactive', 'Pending', 'Rejected', 'RateLimited'];

function log(action: string, details: Record<string, unknown>, actor: string | null = 'u1'): AuditLog {
  return {
    id: `${action}-${actor}`,
    occurredAt: '2026-12-31T12:00:00Z',
    actorId: actor,
    actorName: actor ? 'Ana Lima' : 'System',
    actorEmail: null,
    action,
    entityType: action.split('.')[0],
    entityId: null,
    subjectUserId: actor,
    subjectName: actor ? 'Ana Lima' : null,
    details,
  };
}

const FAILED_UNKNOWN = log('Auth.LoginFailed', { reason: 'InvalidCredentials', emailHash: '0123456789abcdef' }, null);
const PROFILE = log('Profile.Updated', { changedFields: ['name', 'phone'] });

async function render() {
  TestBed.configureTestingModule({
    imports: [AuditLogListComponent],
    providers: [
      provideRouter([]),
      provideTranslateService({ fallbackLang: 'pt' }),
      {
        provide: AuditService,
        useValue: {
          list: () =>
            of({ items: [FAILED_UNKNOWN, PROFILE], page: 1, pageSize: 20, totalItems: 2, totalPages: 1 }),
          actions: () => of(NEW_ACTIONS.map((action) => ({ action, entityType: action.split('.')[0] }))),
        },
      },
    ],
  });
  const translate = TestBed.inject(TranslateService);
  translate.setTranslation('pt', pt);
  translate.use('pt');
  const fixture = TestBed.createComponent(AuditLogListComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

describe('AuditLogListComponent', () => {
  it('has pt and en labels for every new action and failure reason', () => {
    for (const messages of [pt, en]) {
      const audit = messages.audit as {
        action: Record<string, string>;
        reason: Record<string, string>;
        entity: Record<string, string>;
      };
      for (const action of NEW_ACTIONS) {
        expect(audit.action[action], action).toBeTruthy();
      }
      for (const reason of REASONS) {
        expect(audit.reason[reason], reason).toBeTruthy();
      }
      expect(audit.entity['Profile']).toBeTruthy();
    }
  });

  it('labels the new actions and shows an unknown actor as the system', async () => {
    const fixture = await render();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(text).toContain('Falha de login');
    expect(text).toContain('Perfil atualizado');
    expect(text).toContain('Sistema');
  });

  it('offers the new actions in the action filter', async () => {
    const fixture = await render();
    const options = Array.from(
      (fixture.nativeElement as HTMLElement).querySelectorAll('option'),
      (option) => option.textContent?.trim(),
    );

    expect(options).toEqual(expect.arrayContaining(['Login realizado', 'Senha alterada', 'Logout']));
  });

  it('shows the failure reason and the changed field names in the details', async () => {
    const fixture = await render();
    const buttons = (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('button.toggle-details');
    Array.from(buttons).slice(0, 2).forEach((button) => button.click());
    fixture.detectChanges();
    const text = (fixture.nativeElement as HTMLElement).textContent ?? '';

    expect(text).toContain('E-mail ou senha inválidos');
    expect(text).toContain('Hash do e-mail');
    expect(text).toContain('Campos alterados');
    expect(text).toContain('Nome');
    expect(text).toContain('Telefone');
    expect(text).not.toContain('InvalidCredentials');
  });
});
