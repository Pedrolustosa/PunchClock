import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { of } from 'rxjs';
import { Punch, PunchType, TodayPunches } from '../../../core/models/punch.model';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../../testing/i18n';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { PunchService } from '../../punch/punch.service';
import { DashboardComponent } from './dashboard.component';

function punch(type: PunchType, punchedAt: string): Punch {
  return {
    id: type,
    type,
    punchedAt,
    workDate: '2026-12-29',
    origin: 'Clock',
    locationStatus: 'NotCollected',
    locationSiteName: null,
  };
}

const TODAY: TodayPunches = {
  workDate: '2026-12-29',
  serverTime: '2026-12-29T15:00:00Z',
  punches: [punch('Entry', '2026-12-29T11:02:00Z'), punch('LunchStart', '2026-12-29T15:00:00Z')],
  allowedTypes: ['LunchEnd'],
  summary: {
    status: 'OnLunch',
    workedSeconds: 4 * 3600,
    lunchSeconds: 0,
    firstEntryAt: '2026-12-29T11:02:00Z',
    lastPunchAt: '2026-12-29T15:00:00Z',
  },
};

async function render(workTimeZone?: string): Promise<ComponentFixture<DashboardComponent>> {
  TestBed.configureTestingModule({
    imports: [DashboardComponent],
    providers: [
      provideRouter([]),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
      useWorkTimeZone(workTimeZone),
      { provide: PunchService, useValue: { loadToday: vi.fn(() => of(TODAY)) } },
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(DashboardComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  fixture.detectChanges();
  return fixture;
}

function times(fixture: ComponentFixture<DashboardComponent>): [string | null, string][] {
  return Array.from(
    (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLTimeElement>('time[datetime]'),
    (item) => [item.getAttribute('datetime'), item.textContent?.trim() ?? ''],
  );
}

describe('DashboardComponent time zone', () => {
  it('shows the punches of the day in the company time zone', async () => {
    const fixture = await render();

    expect(times(fixture)).toEqual([
      ['2026-12-29T11:02:00Z', '08:02'],
      ['2026-12-29T15:00:00Z', '12:00'],
    ]);
    expect((fixture.nativeElement as HTMLElement).textContent).toContain('08:02');
  });

  it('follows another company time zone', async () => {
    const fixture = await render('Asia/Tokyo');

    expect(times(fixture)).toEqual([
      ['2026-12-29T11:02:00Z', '20:02'],
      ['2026-12-29T15:00:00Z', '00:00'],
    ]);
  });
});
