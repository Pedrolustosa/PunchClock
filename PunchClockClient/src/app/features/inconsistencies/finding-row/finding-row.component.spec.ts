import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { Observable, of, throwError } from 'rxjs';
import { Explanation, Finding } from '../../../core/models/inconsistency.model';
import { InconsistencyService } from '../../../core/services/inconsistency.service';
import { textOf } from '../../../../testing/dom';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { FindingRowComponent } from './finding-row.component';

const FINDING: Finding = {
  userId: 'u2',
  employeeName: 'Bruno Lima',
  department: 'Operações',
  workDate: '2026-12-24',
  code: 'UnusualHour',
  severity: 'Medium',
  facts: { times: '23:00' },
  dismissed: false,
  dismissedAt: null,
  dismissedByName: null,
  note: null,
};

function failure(status: number, retryAfter?: string): HttpErrorResponse {
  const headers = retryAfter ? new HttpHeaders({ 'Retry-After': retryAfter }) : new HttpHeaders();
  return new HttpErrorResponse({
    status,
    headers,
    error: { detail: 'Limite de explicações por hora atingido. Tente novamente mais tarde.' },
  });
}

function render(answers: Observable<Explanation>[]): {
  fixture: ComponentFixture<FindingRowComponent>;
  explain: ReturnType<typeof vi.fn>;
} {
  const explain = vi.fn();
  answers.forEach((answer) => explain.mockReturnValueOnce(answer));
  TestBed.configureTestingModule({
    imports: [FindingRowComponent],
    providers: [
      provideRouter([]),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      useWorkTimeZone(),
      { provide: InconsistencyService, useValue: { explain } },
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(FindingRowComponent);
  fixture.componentRef.setInput('finding', FINDING);
  fixture.componentRef.setInput('explainerEnabled', true);
  fixture.detectChanges();
  return { fixture, explain };
}

function explainButton(fixture: ComponentFixture<FindingRowComponent>): HTMLButtonElement {
  const button = (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.explain-button');
  if (!button) {
    throw new Error('No explain button');
  }
  return button;
}

function errorText(fixture: ComponentFixture<FindingRowComponent>): string {
  return (fixture.nativeElement as HTMLElement).querySelector('.explain-error')?.textContent?.trim() ?? '';
}

describe('FindingRowComponent explanation limit', () => {
  it('shows the waiting time from Retry-After and keeps the button usable', () => {
    const { fixture, explain } = render([
      throwError(() => failure(429, '600')),
      of({ text: 'Horário fora do padrão.' }),
    ]);

    explainButton(fixture).click();
    fixture.detectChanges();

    expect(errorText(fixture)).toBe(
      'Limite de explicações por IA atingido. Tente novamente em 10 min.',
    );
    expect(explainButton(fixture).disabled).toBe(false);

    explainButton(fixture).click();
    fixture.detectChanges();

    expect(explain).toHaveBeenCalledTimes(2);
    expect(textOf(fixture)).toContain('Horário fora do padrão.');
  });

  it('rounds the waiting time up to whole minutes', () => {
    const { fixture } = render([throwError(() => failure(429, '61'))]);

    explainButton(fixture).click();
    fixture.detectChanges();

    expect(errorText(fixture)).toContain('2 min');
  });

  it('falls back to the server message when the header is missing', () => {
    const { fixture } = render([throwError(() => failure(429))]);

    explainButton(fixture).click();
    fixture.detectChanges();

    expect(errorText(fixture)).not.toContain('{{minutes}}');
    expect(errorText(fixture).length).toBeGreaterThan(0);
  });

  it('keeps the generic message when the provider fails', () => {
    const { fixture } = render([throwError(() => failure(503))]);

    explainButton(fixture).click();
    fixture.detectChanges();

    expect(errorText(fixture)).toBe('Não foi possível gerar a explicação agora.');
  });
});
