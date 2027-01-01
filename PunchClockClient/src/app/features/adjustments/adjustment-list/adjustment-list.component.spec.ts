import { provideHttpClient } from '@angular/common/http';
import { provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { RouterTestingHarness } from '@angular/router/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { Adjustment } from '../../../core/models/adjustment.model';
import { textOf } from '../../../../testing/dom';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { AdjustmentService } from '../adjustment.service';
import { AdjustmentListComponent } from './adjustment-list.component';

const CHANGE: Adjustment = {
  id: 'a1',
  workDate: '2026-12-14',
  kind: 'Change',
  punchType: 'Entry',
  punchId: 'p1',
  currentPunchedAt: '2026-12-14T11:10:00Z',
  requestedAt: '2026-12-14T11:00:00Z',
  reason: 'Cheguei no horário',
  status: 'Approved',
  createdAt: '2026-12-15T02:30:00Z',
  updatedAt: '2026-12-15T13:00:00Z',
  decidedAt: '2026-12-15T13:00:00Z',
  decidedByName: 'Marina Alves',
  decisionNote: null,
};

async function render(workTimeZone?: string): Promise<RouterTestingHarness> {
  const page = { items: [CHANGE], page: 1, pageSize: 10, totalItems: 1, totalPages: 1 };
  TestBed.configureTestingModule({
    providers: [
      provideRouter([{ path: 'adjustments', component: AdjustmentListComponent }]),
      provideHttpClient(),
      provideHttpClientTesting(),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      useWorkTimeZone(workTimeZone),
      { provide: AdjustmentService, useValue: { list: vi.fn(() => of(page)), cancel: vi.fn() } },
    ],
  });
  usePortuguese();
  const harness = await RouterTestingHarness.create();
  await harness.navigateByUrl('/adjustments', AdjustmentListComponent);
  harness.detectChanges();
  return harness;
}

describe('AdjustmentListComponent time zone', () => {
  it('shows the current and requested times in the company time zone', async () => {
    const text = textOf((await render()).fixture);

    expect(text).toContain('08:10');
    expect(text).toContain('08:00');
    expect(text).not.toContain('11:10');
  });

  it('shows when the request was sent and decided in the company time zone', async () => {
    const text = textOf((await render()).fixture);

    expect(text).toContain('14/12/2026, 23:30');
    expect(text).toContain('15/12/2026, 10:00');
  });

  it('follows another company time zone', async () => {
    const text = textOf((await render('Asia/Tokyo')).fixture);

    expect(text).toContain('20:10');
    expect(text).toContain('15/12/2026, 11:30');
  });
});
