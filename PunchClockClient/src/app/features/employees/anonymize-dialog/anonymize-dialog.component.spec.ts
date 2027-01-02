import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { Observable, of, throwError } from 'rxjs';
import {
  AnonymizationResult,
  AnonymizePayload,
  Employee,
} from '../../../core/models/employee.model';
import { usePortuguese } from '../../../../testing/i18n';
import { EmployeeService } from '../employee.service';
import { AnonymizeDialogComponent } from './anonymize-dialog.component';

const FORMER: Employee = {
  id: 'ana',
  fullName: 'Ana Lima',
  email: 'ana@punchclock.dev',
  phoneNumber: null,
  roles: ['Employee'],
  isActive: false,
  registrationNumber: null,
  jobTitle: null,
  department: null,
  createdAt: '2020-01-10T12:00:00Z',
  managerId: null,
  managerName: null,
  registrationStatus: 'Approved',
  anonymizedAt: null,
};

const DONE: AnonymizationResult = {
  anonymizedAt: '2027-01-01T12:00:00Z',
  tables: { users: 1, absences: 2 },
  retentionOverridden: false,
};

function retentionConflict(): HttpErrorResponse {
  return new HttpErrorResponse({
    status: 409,
    error: {
      status: 409,
      title: 'Conflict',
      detail: 'Records must be kept.',
      code: 'user.anonymization_retention',
      params: { minDays: 1825, lastActivity: '2026-03-01' },
    },
  });
}

interface Rendered {
  fixture: ComponentFixture<AnonymizeDialogComponent>;
  element: HTMLElement;
  anonymize: ReturnType<typeof vi.fn>;
  closed: ReturnType<typeof vi.fn>;
}

function render(...responses: Observable<AnonymizationResult>[]): Rendered {
  const anonymize = vi.fn<(id: string, payload: AnonymizePayload) => Observable<AnonymizationResult>>();
  for (const response of responses) {
    anonymize.mockReturnValueOnce(response);
  }
  TestBed.configureTestingModule({
    imports: [AnonymizeDialogComponent],
    providers: [
      provideTranslateService({ fallbackLang: 'pt' }),
      { provide: EmployeeService, useValue: { anonymize } },
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(AnonymizeDialogComponent);
  fixture.componentRef.setInput('employee', FORMER);
  const closed = vi.fn();
  fixture.componentInstance.closed.subscribe(closed);
  fixture.detectChanges();
  return { fixture, element: fixture.nativeElement as HTMLElement, anonymize, closed };
}

function confirmButton(element: HTMLElement): HTMLButtonElement {
  const button = element.querySelector<HTMLButtonElement>('.anonymize-confirm');
  if (!button) {
    throw new Error('No confirm button');
  }
  return button;
}

function choose(rendered: Rendered, reason: string): void {
  const select = rendered.element.querySelector<HTMLSelectElement>('#anonymizeReason');
  if (!select) {
    throw new Error('No reason select');
  }
  select.value = reason;
  select.dispatchEvent(new Event('change'));
  rendered.fixture.detectChanges();
}

function type(rendered: Rendered, text: string): void {
  const input = rendered.element.querySelector<HTMLInputElement>('#anonymizeConfirmation');
  if (!input) {
    throw new Error('No confirmation input');
  }
  input.value = text;
  input.dispatchEvent(new Event('input'));
  rendered.fixture.detectChanges();
}

function override(element: HTMLElement): HTMLInputElement | null {
  return element.querySelector<HTMLInputElement>('.anonymize-override input');
}

describe('AnonymizeDialogComponent', () => {
  it('warns that the action is irreversible', () => {
    const { element } = render();

    expect(element.querySelector('.anonymize-warning')?.textContent).toContain('Ação irreversível');
    expect(element.querySelector('label[for="anonymizeConfirmation"]')?.textContent).toContain(
      'Digite ANONIMIZAR para confirmar',
    );
  });

  it('enables the confirmation only with a reason and the exact word', () => {
    const rendered = render();
    expect(confirmButton(rendered.element).disabled).toBe(true);

    choose(rendered, 'RetentionElapsed');
    expect(confirmButton(rendered.element).disabled).toBe(true);

    type(rendered, 'anonimizar');
    expect(confirmButton(rendered.element).disabled).toBe(true);

    type(rendered, 'ANONIMIZAR');
    expect(confirmButton(rendered.element).disabled).toBe(false);
  });

  it('needs a reason even with the word typed', () => {
    const rendered = render();

    type(rendered, 'ANONIMIZAR');

    expect(confirmButton(rendered.element).disabled).toBe(true);
  });

  it('offers to ignore the period only for a data subject request after a retention conflict', () => {
    const rendered = render(throwError(retentionConflict), of(DONE));
    choose(rendered, 'DataSubjectRequest');
    type(rendered, 'ANONIMIZAR');
    expect(override(rendered.element)).toBeNull();

    confirmButton(rendered.element).click();
    rendered.fixture.detectChanges();

    expect(rendered.element.querySelector('.anonymize-error')?.textContent).toContain('1825 dias');
    expect(rendered.element.querySelector('.anonymize-error')?.textContent).toContain('2026-03-01');
    expect(override(rendered.element)).not.toBeNull();

    choose(rendered, 'Other');
    expect(override(rendered.element)).toBeNull();

    choose(rendered, 'DataSubjectRequest');
    const checkbox = override(rendered.element);
    checkbox?.click();
    rendered.fixture.detectChanges();
    confirmButton(rendered.element).click();

    expect(rendered.anonymize).toHaveBeenLastCalledWith('ana', {
      reasonCode: 'DataSubjectRequest',
      overrideRetention: true,
    });
  });

  it('never sends the override for another reason', () => {
    const rendered = render(throwError(retentionConflict), of(DONE));
    choose(rendered, 'RetentionElapsed');
    type(rendered, 'ANONIMIZAR');

    confirmButton(rendered.element).click();
    rendered.fixture.detectChanges();
    confirmButton(rendered.element).click();

    expect(override(rendered.element)).toBeNull();
    expect(rendered.anonymize).toHaveBeenLastCalledWith('ana', {
      reasonCode: 'RetentionElapsed',
      overrideRetention: false,
    });
  });

  it('shows the open months of the conflict', () => {
    const openMonths = new HttpErrorResponse({
      status: 409,
      error: {
        status: 409,
        title: 'Conflict',
        code: 'user.anonymization_open_months',
        params: { months: '2026-11, 2026-12' },
      },
    });
    const rendered = render(throwError(() => openMonths));
    choose(rendered, 'Other');
    type(rendered, 'ANONIMIZAR');

    confirmButton(rendered.element).click();
    rendered.fixture.detectChanges();

    expect(rendered.element.querySelector('.anonymize-error')?.textContent).toContain(
      '2026-11, 2026-12',
    );
  });

  it('shows the rows per table and reports the change when closed', () => {
    const rendered = render(of(DONE));
    choose(rendered, 'RetentionElapsed');
    type(rendered, 'ANONIMIZAR');

    confirmButton(rendered.element).click();
    rendered.fixture.detectChanges();

    expect(rendered.element.querySelector('.anonymize-done')?.textContent).toContain(
      'Anonimização concluída.',
    );
    const rows = Array.from(rendered.element.querySelectorAll('.anonymize-summary li')).map((item) =>
      Array.from(item.querySelectorAll('span')).map((cell) => cell.textContent?.trim()),
    );
    expect(rows).toEqual([
      ['absences', '2'],
      ['users', '1'],
    ]);

    const close = Array.from(rendered.element.querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Fechar',
    );
    close?.click();
    expect(rendered.closed).toHaveBeenCalledWith(true);
  });

  it('reports no change when cancelled', () => {
    const rendered = render();

    const cancel = Array.from(rendered.element.querySelectorAll('button')).find(
      (button) => button.textContent?.trim() === 'Cancelar',
    );
    cancel?.click();

    expect(rendered.closed).toHaveBeenCalledWith(false);
  });
});
