import { HttpErrorResponse, HttpHeaders } from '@angular/common/http';
import { TestBed } from '@angular/core/testing';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';
import en from '../../../../public/i18n/en.json';
import pt from '../../../../public/i18n/pt.json';
import { ProblemDetails } from '../models/auth.model';
import { codedErrorMessage, resolveHttpErrorMessage } from './http-error';

const translate = { instant: (key: string) => key } as unknown as TranslateService;

describe('resolveHttpErrorMessage', () => {
  it('explains rate limiting instead of a generic failure', () => {
    const error = new HttpErrorResponse({ status: 429 });

    expect(resolveHttpErrorMessage(error, translate)).toBe('errors.http.429');
  });

  it('tells how long to wait when the server sends Retry-After', () => {
    const withParams = {
      instant: (key: string, params?: { minutes: number }) => `${key}:${params?.minutes}`,
    } as unknown as TranslateService;
    const error = new HttpErrorResponse({
      status: 429,
      headers: new HttpHeaders({ 'Retry-After': '899' }),
    });

    expect(resolveHttpErrorMessage(error, withParams)).toBe('errors.http.429WithWait:15');
  });

  it('keeps the plain rate limit message when Retry-After is not a number of seconds', () => {
    const error = new HttpErrorResponse({
      status: 429,
      headers: new HttpHeaders({ 'Retry-After': 'Fri, 01 Jan 2027 12:05:30 GMT' }),
    });

    expect(resolveHttpErrorMessage(error, translate)).toBe('errors.http.429');
  });

  it('falls back to the generic message for unknown statuses', () => {
    expect(resolveHttpErrorMessage(new HttpErrorResponse({ status: 502 }), translate)).toBe(
      'errors.http.generic',
    );
  });
});

function problem(status: number, body: ProblemDetails, headers?: HttpHeaders): HttpErrorResponse {
  return new HttpErrorResponse({ status, error: body, headers });
}

function realTranslate(language: 'pt' | 'en'): TranslateService {
  TestBed.configureTestingModule({ providers: [provideTranslateService({ fallbackLang: 'en' })] });
  const service = TestBed.inject(TranslateService);
  service.setTranslation('pt', pt);
  service.setTranslation('en', en);
  service.use(language);
  return service;
}

const DECIDED = {
  status: 400,
  detail: 'Only pending requests can be decided.',
  code: 'adjustment.already_decided',
};

describe('resolveHttpErrorMessage with error codes', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('translates a known code in the current language and follows a language change', () => {
    const service = realTranslate('pt');
    const error = problem(409, {
      status: 409,
      detail: 'There is already a pending request for this punch.',
      code: 'adjustment.duplicate_pending',
    });

    expect(resolveHttpErrorMessage(error, service)).toBe(
      'Já existe uma solicitação pendente para esta batida.',
    );
    service.use('en');
    expect(resolveHttpErrorMessage(error, service)).toBe(
      'There is already a pending request for this punch.',
    );
  });

  it('translates a code sent with a 400 instead of showing the English detail', () => {
    const service = realTranslate('pt');

    expect(resolveHttpErrorMessage(problem(400, DECIDED), service)).toBe(
      'Somente solicitações pendentes podem ser decididas.',
    );
  });

  it('fills the placeholders with the params', () => {
    const service = realTranslate('pt');
    const error = problem(400, {
      status: 400,
      detail: 'The period cannot exceed 93 days.',
      code: 'report.period_too_long',
      params: { maxDays: 93 },
      errors: [{ field: 'dateTo', message: 'The period cannot exceed 93 days.' }],
    });

    expect(resolveHttpErrorMessage(error, service)).toBe('O período não pode passar de 93 dias.');
    service.use('en');
    expect(resolveHttpErrorMessage(error, service)).toBe('The period cannot exceed 93 days.');
  });

  it('translates 403, 404 and 503 codes too', () => {
    const service = realTranslate('pt');

    expect(
      resolveHttpErrorMessage(problem(403, { detail: 'x', code: 'team.not_member' }), service),
    ).toBe('O funcionário não pertence à sua equipe.');
    expect(
      resolveHttpErrorMessage(problem(404, { detail: 'x', code: 'holiday.not_found' }), service),
    ).toBe('Feriado não encontrado.');
    expect(
      resolveHttpErrorMessage(
        problem(503, { detail: 'x', code: 'inconsistency.explanation_unavailable' }),
        service,
      ),
    ).toBe('Não foi possível gerar a explicação agora.');
  });

  it('shows the server detail for an unknown code', () => {
    const service = realTranslate('pt');
    const error = problem(409, { detail: 'Something new happened.', code: 'future.new_rule' });

    expect(resolveHttpErrorMessage(error, service)).toBe('Something new happened.');
  });

  it('falls back to the status text for an unknown code without detail', () => {
    const service = realTranslate('pt');

    expect(resolveHttpErrorMessage(problem(409, { code: 'future.new_rule' }), service)).toBe(
      pt.errors.http['409'],
    );
  });

  it('uses the status text when a 409 has no code', () => {
    const service = realTranslate('pt');
    const error = problem(409, { detail: 'Email is already registered.' });

    expect(resolveHttpErrorMessage(error, service)).toBe(pt.errors.http['409']);
  });

  it('ignores a malformed code', () => {
    const service = realTranslate('pt');
    const error = problem(404, { detail: 'Not here.', code: '<b>x</b>' });

    expect(resolveHttpErrorMessage(error, service)).toBe(pt.errors.http['404']);
  });

  it('drops params that are not text or numbers', () => {
    const calls: unknown[] = [];
    const translate = (key: string, params?: unknown): string => {
      calls.push(params);
      return key;
    };
    const body = {
      detail: 'x',
      code: 'report.period_too_long',
      params: { maxDays: 93, nested: { a: 1 } },
    } as unknown as ProblemDetails;

    codedErrorMessage(problem(400, body), translate);

    expect(calls[0]).toEqual({ maxDays: 93 });
  });

  it('keeps showing the field message of a 422 even with a code', () => {
    const service = realTranslate('pt');
    const error = problem(422, {
      detail: 'One or more validation errors occurred.',
      code: 'schedule.effective_date_too_far',
      errors: [
        {
          field: 'effectiveFrom',
          message: 'The schedule cannot start more than 90 days from today.',
        },
      ],
    });

    expect(resolveHttpErrorMessage(error, service)).toBe(
      'The schedule cannot start more than 90 days from today.',
    );
  });

  it('keeps the wait time on a 429 with Retry-After', () => {
    const service = realTranslate('pt');
    const error = problem(
      429,
      { detail: 'Too many sign-in attempts.', code: 'auth.too_many_login_attempts' },
      new HttpHeaders({ 'Retry-After': '899' }),
    );

    expect(resolveHttpErrorMessage(error, service)).toBe(
      'Muitas tentativas. Tente novamente em 15 min.',
    );
  });

  it('keeps the closed month in month/year form', () => {
    const service = realTranslate('pt');
    const error = problem(409, {
      detail: 'The month 2026-05 is closed and cannot be changed.',
      code: 'month.closed',
      params: { month: '2026-05' },
      errors: [{ field: 'month', message: 'The month 2026-05 is closed and cannot be changed.' }],
    });

    expect(resolveHttpErrorMessage(error, service)).toBe(
      'O mês 05/2026 está fechado e não pode ser alterado.',
    );
  });
});
