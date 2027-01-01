import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { TeamToday } from '../../../core/models/team-dashboard.model';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { TeamDashboardService } from '../team-dashboard.service';
import { TeamTodayComponent } from './team-today.component';

const TODAY: TeamToday = {
  date: '2026-12-29',
  serverTime: '2026-12-29T15:00:00Z',
  counts: {
    working: 1,
    onLunch: 0,
    finished: 0,
    late: 0,
    noShow: 0,
    notStarted: 0,
    absent: 0,
    holiday: 0,
    dayOff: 0,
    total: 1,
    expectedToday: 1,
  },
  items: [
    {
      userId: 'u2',
      fullName: 'Bruno Lima',
      email: 'bruno@punchclock.dev',
      department: 'Operações',
      status: 'Working',
      absenceKind: null,
      firstEntryAt: '2026-12-29T11:05:00Z',
      lastPunchAt: '2026-12-29T14:40:00Z',
      workedSeconds: 3600,
      expectedStart: '08:00',
    },
  ],
};

async function render(workTimeZone?: string): Promise<ComponentFixture<TeamTodayComponent>> {
  TestBed.configureTestingModule({
    imports: [TeamTodayComponent],
    providers: [
      provideRouter([]),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      useWorkTimeZone(workTimeZone),
      { provide: TeamDashboardService, useValue: { today: vi.fn(() => of(TODAY)) } },
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(TeamTodayComponent);
  fixture.detectChanges();
  await new Promise((resolve) => setTimeout(resolve, 0));
  fixture.detectChanges();
  return fixture;
}

function cell(fixture: ComponentFixture<TeamTodayComponent>, selector: string): string {
  return (fixture.nativeElement as HTMLElement).querySelector(selector)?.textContent?.trim() ?? '';
}

describe('TeamTodayComponent time zone', () => {
  it('shows the first and last punch in the company time zone', async () => {
    const fixture = await render();

    expect(cell(fixture, '.first-entry')).toBe('08:05');
    expect(cell(fixture, '.last-punch')).toBe('11:40');
    fixture.destroy();
  });

  it('follows another company time zone', async () => {
    const fixture = await render('Asia/Tokyo');

    expect(cell(fixture, '.first-entry')).toBe('20:05');
    expect(cell(fixture, '.last-punch')).toBe('23:40');
    fixture.destroy();
  });
});
