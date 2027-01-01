import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, TestRequest, provideHttpClientTesting } from '@angular/common/http/testing';
import { Location } from '@angular/common';
import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { AdjustmentDetail, AdminAdjustment } from '../../../core/models/adjustment.model';
import { AuthService } from '../../../core/services/auth.service';
import { textOf, typeInto } from '../../../../testing/dom';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { makeUser } from '../../../../testing/users';
import { AdjustmentReviewListComponent } from '../adjustment-review-list/adjustment-review-list.component';
import { AdjustmentReviewDetailComponent } from './adjustment-review-detail.component';

const URL = `${environment.apiUrl}/api/adjustments`;

const REQUEST: AdminAdjustment = {
  id: 'a1',
  workDate: '2026-12-14',
  kind: 'Add',
  punchType: 'Exit',
  punchId: null,
  currentPunchedAt: null,
  requestedAt: '2026-12-14T20:00:00Z',
  reason: 'Esqueci de bater a saída',
  status: 'Pending',
  createdAt: '2026-12-15T10:00:00Z',
  updatedAt: '2026-12-15T10:00:00Z',
  decidedAt: null,
  decidedByName: null,
  decisionNote: null,
  employee: { id: 'u2', fullName: 'Bruno Lima', email: 'bruno@punchclock.dev' },
};

const DETAIL: AdjustmentDetail = {
  ...REQUEST,
  dayBefore: [{ type: 'Entry', punchedAt: '2026-12-14T11:00:00Z' }],
  dayAfter: [
    { type: 'Entry', punchedAt: '2026-12-14T11:00:00Z' },
    { type: 'Exit', punchedAt: '2026-12-14T20:00:00Z' },
  ],
  isApplicable: true,
  invalidReason: null,
};

function page(items: AdminAdjustment[]) {
  return { items, page: 1, pageSize: 10, totalItems: items.length, totalPages: 1 };
}

async function render(url: string) {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([
        { path: 'adjustments/review', component: AdjustmentReviewListComponent },
        { path: 'adjustments/review/:id', component: AdjustmentReviewDetailComponent },
      ]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      { provide: AuthService, useValue: { currentUser: signal(makeUser(['Manager'])).asReadonly() } },
      useWorkTimeZone(),
    ],
  });
  usePortuguese();
  const http = TestBed.inject(HttpTestingController);
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl(url);
  return { harness, http, router: TestBed.inject(Router) };
}

function expectList(http: HttpTestingController): TestRequest {
  return http.expectOne((request) => request.method === 'GET' && request.url === URL);
}

async function openDetail(url = '/adjustments/review/a1') {
  const rendered = await render(url);
  rendered.http.expectOne(`${URL}/a1`).flush(DETAIL);
  rendered.harness.detectChanges();
  return rendered;
}

function click(harness: RouterTestingHarness, selector: string): void {
  const element = harness.routeNativeElement?.querySelector<HTMLElement>(selector);
  if (!element) {
    throw new Error(`No element ${selector}`);
  }
  element.click();
  harness.detectChanges();
}

function confirmDialog(harness: RouterTestingHarness) {
  return harness.fixture.debugElement.query((element) => element.name === 'app-confirm-dialog');
}

function failDecision(http: HttpTestingController, action: 'approve' | 'reject', status: number): void {
  http.expectOne(`${URL}/a1/${action}`).flush(null, { status, statusText: 'Error' });
}

describe('Adjustment review', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('lists the pending requests and opens the detail', async () => {
    const { harness, http, router } = await render('/adjustments/review');

    const list = expectList(http);
    expect(list.request.params.get('status')).toBe('Pending');
    list.flush(page([REQUEST]));
    harness.detectChanges();
    expect(textOf(harness.fixture)).toContain('Bruno Lima');
    expect(textOf(harness.fixture)).toContain('Esqueci de bater a saída');

    click(harness, '.review-link');
    await harness.fixture.whenStable();
    http.expectOne(`${URL}/a1`).flush(DETAIL);
    harness.detectChanges();

    expect(router.url).toBe('/adjustments/review/a1');
    expect(textOf(harness.fixture)).toContain('Revisar solicitação');
  });

  it('shows the requested time and the sending date in the company time zone', async () => {
    const { harness, http } = await render('/adjustments/review');
    expectList(http).flush(page([REQUEST]));
    harness.detectChanges();
    const text = textOf(harness.fixture);

    expect(text).toContain('17:00');
    expect(text).toContain('15/12/2026, 07:00');
    expect(text).not.toContain('20:00');
  });

  it('shows the day before and after in the company time zone', async () => {
    const { harness } = await openDetail();
    const text = textOf(harness.fixture);

    expect(text).toContain('08:00');
    expect(text).toContain('17:00');
    expect(text).toContain('15/12/2026, 07:00');
    expect(text).not.toContain('11:00');
    expect(text).not.toContain('20:00');
  });

  it('shows the decision notice once when coming back to the list', async () => {
    window.history.replaceState({ approvalNotice: 'rejected' }, '');
    const { harness, http } = await render('/adjustments/review');

    expectList(http).flush(page([]));
    harness.detectChanges();

    expect(textOf(harness.fixture)).toContain('Solicitação rejeitada.');
    expect((window.history.state as { approvalNotice: string | null }).approvalNotice).toBeNull();
  });

  it('shows the empty pending list', async () => {
    const { harness, http } = await render('/adjustments/review');

    expectList(http).flush(page([]));
    harness.detectChanges();

    expect(textOf(harness.fixture)).toContain('Nenhuma solicitação pendente.');
  });

  it('approves after confirming and goes back to the list with a notice', async () => {
    const { harness, http, router } = await openDetail();

    click(harness, '.approve-button');
    expect(http.match(`${URL}/a1/approve`)).toHaveLength(0);
    confirmDialog(harness).triggerEventHandler('confirmed');
    const approve = http.expectOne(`${URL}/a1/approve`);
    expect(approve.request.body).toEqual({ note: null });
    approve.flush({ ...REQUEST, status: 'Approved' });
    http.expectOne(`${URL}/pending-count`).flush({ count: 0 });
    await harness.fixture.whenStable();
    expectList(http).flush(page([]));
    harness.detectChanges();

    expect(router.url).toBe('/adjustments/review');
    expect(TestBed.inject(Location).getState()).toMatchObject({ approvalNotice: 'approved' });
  });

  it('does nothing when the approval is cancelled', async () => {
    const { harness, http } = await openDetail();

    click(harness, '.approve-button');
    confirmDialog(harness).triggerEventHandler('cancelled');
    harness.detectChanges();

    expect(confirmDialog(harness)).toBeNull();
    http.expectNone(`${URL}/a1/approve`);
  });

  it('requires a note to reject and sends it', async () => {
    const { harness, http, router } = await openDetail();

    click(harness, '.reject-button');
    expect(textOf(harness.fixture)).toContain('Informe uma observação de pelo menos 3 caracteres.');
    http.expectNone(`${URL}/a1/reject`);

    typeInto(harness.fixture, '#decisionNote', '  Sem comprovante  ');
    click(harness, '.reject-button');
    const reject = http.expectOne(`${URL}/a1/reject`);
    expect(reject.request.body).toEqual({ note: 'Sem comprovante' });
    reject.flush({ ...REQUEST, status: 'Rejected' });
    http.expectOne(`${URL}/pending-count`).flush({ count: 0 });
    await harness.fixture.whenStable();
    expectList(http).flush(page([]));
    harness.detectChanges();

    expect(router.url).toBe('/adjustments/review');
    expect(TestBed.inject(Location).getState()).toMatchObject({ approvalNotice: 'rejected' });
  });

  it('stays on the detail with a message when the request was already decided', async () => {
    const { harness, http, router } = await openDetail();

    typeInto(harness.fixture, '#decisionNote', 'Sem comprovante');
    click(harness, '.reject-button');
    failDecision(http, 'reject', 409);
    harness.detectChanges();

    expect(router.url).toBe('/adjustments/review/a1');
    expect(harness.routeNativeElement?.querySelector('.action-error')?.textContent).toContain(
      'Este registro já existe.',
    );
    expect(harness.routeNativeElement?.querySelector<HTMLButtonElement>('.reject-button')?.disabled).toBe(false);
  });

  it('shows the permission message on 403', async () => {
    const { harness, http, router } = await openDetail();

    click(harness, '.approve-button');
    confirmDialog(harness).triggerEventHandler('confirmed');
    failDecision(http, 'approve', 403);
    harness.detectChanges();

    expect(router.url).toBe('/adjustments/review/a1');
    expect(confirmDialog(harness)).toBeNull();
    expect(harness.routeNativeElement?.querySelector('.action-error')?.textContent).toContain(
      'Você não tem permissão para executar esta ação.',
    );
  });

  it('reloads the detail when the server refuses the decision with 400', async () => {
    const { harness, http } = await openDetail();

    click(harness, '.approve-button');
    confirmDialog(harness).triggerEventHandler('confirmed');
    http.expectOne(`${URL}/a1/approve`).flush(
      { errors: [{ field: 'kind', message: 'O dia mudou desde a solicitação.' }] },
      { status: 400, statusText: 'Bad Request' },
    );
    http.expectOne(`${URL}/pending-count`).flush({ count: 1 });
    http.expectOne(`${URL}/a1`).flush({ ...DETAIL, isApplicable: false });
    harness.detectChanges();

    expect(textOf(harness.fixture)).toContain('O dia mudou desde a solicitação.');
    expect(harness.routeNativeElement?.querySelector<HTMLButtonElement>('.approve-button')?.disabled).toBe(true);
  });
});
