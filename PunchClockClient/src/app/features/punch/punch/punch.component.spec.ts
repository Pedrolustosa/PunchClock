import { HttpErrorResponse } from '@angular/common/http';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { provideTranslateService } from '@ngx-translate/core';
import { of, throwError } from 'rxjs';
import {
  DeviceLocationResult,
  GeolocationMode,
  GeolocationSettings,
} from '../../../core/models/geolocation.model';
import { Punch, PunchType, TodayPunches } from '../../../core/models/punch.model';
import { DeviceLocationService } from '../../../core/services/device-location.service';
import { GeolocationApiService } from '../../../core/services/geolocation-api.service';
import { useWorkTimeZone } from '../../../../testing/time-zone';
import { PunchService } from '../punch.service';
import { PunchComponent } from './punch.component';

const POSITION = { latitude: -8.05, longitude: -34.9, accuracyMeters: 12 };

function today(allowedTypes: PunchType[], punches: Punch[] = []): TodayPunches {
  return {
    workDate: '2026-12-29',
    serverTime: '2026-12-29T11:00:00Z',
    punches,
    allowedTypes,
    summary: {
      status: punches.length ? 'Working' : 'NotStarted',
      workedSeconds: 0,
      lunchSeconds: 0,
      firstEntryAt: null,
      lastPunchAt: null,
    },
  };
}

function punch(type: PunchType): Punch {
  return {
    id: 'p1',
    type,
    punchedAt: '2026-12-29T11:00:00Z',
    workDate: '2026-12-29',
    origin: 'Clock',
    locationStatus: 'NotCollected',
    locationSiteName: null,
  };
}

function settings(mode: GeolocationMode, acknowledged = true): GeolocationSettings {
  return { mode, noticeVersion: 1, acknowledged, maxAccuracyMeters: 100 };
}

interface Scenario {
  settings: GeolocationSettings;
  device?: DeviceLocationResult;
  registerError?: HttpErrorResponse;
}

async function render(scenario: Scenario) {
  const punchService = {
    loadToday: vi
      .fn()
      .mockReturnValueOnce(of(today(['Entry'])))
      .mockReturnValue(of(today(['LunchStart'], [punch('Entry')]))),
    register: vi.fn(() =>
      scenario.registerError ? throwError(() => scenario.registerError) : of(punch('Entry')),
    ),
  };
  const geolocationApi = {
    getSettings: vi.fn(() => of(scenario.settings)),
    acknowledge: vi.fn(() => of(undefined)),
  };
  const deviceLocation = {
    getCurrentPosition: vi.fn(async () => scenario.device ?? { position: POSITION }),
  };
  TestBed.configureTestingModule({
    imports: [PunchComponent],
    providers: [
      provideTranslateService(),
      { provide: PunchService, useValue: punchService },
      { provide: GeolocationApiService, useValue: geolocationApi },
      { provide: DeviceLocationService, useValue: deviceLocation },
    ],
  });
  const fixture = TestBed.createComponent(PunchComponent);
  fixture.detectChanges();
  await fixture.whenStable();
  return { fixture, punchService, geolocationApi, deviceLocation };
}

function buttons(fixture: ComponentFixture<PunchComponent>): HTMLButtonElement[] {
  return Array.from(fixture.nativeElement.querySelectorAll('button.punch-button'));
}

async function clickEntry(fixture: ComponentFixture<PunchComponent>): Promise<void> {
  buttons(fixture)[0].click();
  await fixture.whenStable();
  fixture.detectChanges();
}

function text(fixture: ComponentFixture<PunchComponent>): string {
  return (fixture.nativeElement as HTMLElement).textContent ?? '';
}

describe('PunchComponent', () => {
  it('enables only the punch types the server allows', async () => {
    const { fixture } = await render({ settings: settings('Off') });

    expect(buttons(fixture).map((button) => button.disabled)).toEqual([false, true, true, true]);
  });

  it('registers without location when geolocation is off', async () => {
    const { fixture, punchService, deviceLocation } = await render({ settings: settings('Off') });

    await clickEntry(fixture);

    expect(punchService.register).toHaveBeenCalledWith('Entry', null);
    expect(deviceLocation.getCurrentPosition).not.toHaveBeenCalled();
    expect(punchService.loadToday).toHaveBeenCalledTimes(2);
    expect(buttons(fixture).map((button) => button.disabled)).toEqual([true, false, true, true]);
  });

  it('sends the device position when the notice was acknowledged', async () => {
    const { fixture, punchService } = await render({ settings: settings('Record') });

    await clickEntry(fixture);

    expect(punchService.register).toHaveBeenCalledWith('Entry', POSITION);
  });

  it('asks for the notice first and punches after it is accepted', async () => {
    const { fixture, punchService, geolocationApi } = await render({
      settings: settings('Enforce', false),
    });

    await clickEntry(fixture);
    expect(punchService.register).not.toHaveBeenCalled();
    const dialog = fixture.nativeElement.querySelector('app-location-notice-dialog');
    expect(dialog).not.toBeNull();

    fixture.debugElement
      .query((element) => element.name === 'app-location-notice-dialog')
      .triggerEventHandler('accepted');
    await fixture.whenStable();

    expect(geolocationApi.acknowledge).toHaveBeenCalledTimes(1);
    expect(punchService.register).toHaveBeenCalledWith('Entry', POSITION);
  });

  it('blocks the punch when enforcement is on and the device refuses', async () => {
    const { fixture, punchService } = await render({
      settings: settings('Enforce'),
      device: { failure: 'denied' },
    });

    await clickEntry(fixture);

    expect(punchService.register).not.toHaveBeenCalled();
    expect(text(fixture)).toContain('geolocation.device.denied');
    expect(buttons(fixture)[0].disabled).toBe(false);
  });

  it('punches without location in record mode when the device refuses', async () => {
    const { fixture, punchService } = await render({
      settings: settings('Record'),
      device: { failure: 'timeout' },
    });

    await clickEntry(fixture);

    expect(punchService.register).toHaveBeenCalledWith('Entry', null);
    expect(text(fixture)).toContain('geolocation.skipped');
  });

  it('shows the location error returned by the server', async () => {
    const { fixture } = await render({
      settings: settings('Enforce'),
      registerError: new HttpErrorResponse({
        status: 400,
        error: { errors: [{ field: 'LocationOutsideSite', message: 'Outside' }] },
      }),
    });

    await clickEntry(fixture);

    expect(text(fixture)).toContain('geolocation.error.LocationOutsideSite');
  });
});

function noticeDialog(fixture: ComponentFixture<PunchComponent>) {
  return fixture.debugElement.query((element) => element.name === 'app-location-notice-dialog');
}

async function answerNotice(fixture: ComponentFixture<PunchComponent>, answer: 'accepted' | 'cancelled') {
  noticeDialog(fixture).triggerEventHandler(answer);
  await fixture.whenStable();
  fixture.detectChanges();
}

describe('PunchComponent geolocation flow', () => {
  it('sends the position in enforce mode once the notice was acknowledged', async () => {
    const { fixture, punchService, deviceLocation } = await render({ settings: settings('Enforce') });

    await clickEntry(fixture);

    expect(deviceLocation.getCurrentPosition).toHaveBeenCalledTimes(1);
    expect(punchService.register).toHaveBeenCalledWith('Entry', POSITION);
    expect(noticeDialog(fixture)).toBeNull();
  });

  it('blocks the punch when the notice is declined in enforce mode', async () => {
    const { fixture, punchService, geolocationApi } = await render({
      settings: settings('Enforce', false),
    });

    await clickEntry(fixture);
    await answerNotice(fixture, 'cancelled');

    expect(geolocationApi.acknowledge).not.toHaveBeenCalled();
    expect(punchService.register).not.toHaveBeenCalled();
    expect(text(fixture)).toContain('geolocation.error.LocationRequired');
    expect(noticeDialog(fixture)).toBeNull();
  });

  it('punches without location when the notice is declined in record mode', async () => {
    const { fixture, punchService, geolocationApi, deviceLocation } = await render({
      settings: settings('Record', false),
    });

    await clickEntry(fixture);
    expect(noticeDialog(fixture)).not.toBeNull();
    await answerNotice(fixture, 'cancelled');

    expect(geolocationApi.acknowledge).not.toHaveBeenCalled();
    expect(deviceLocation.getCurrentPosition).not.toHaveBeenCalled();
    expect(punchService.register).toHaveBeenCalledWith('Entry', null);
    expect(text(fixture)).toContain('geolocation.skipped');
  });

  it('asks for the notice again when the server says it is required', async () => {
    const { fixture, punchService } = await render({
      settings: settings('Enforce'),
      registerError: new HttpErrorResponse({
        status: 400,
        error: { errors: [{ field: 'LocationNoticeRequired', message: 'Notice' }] },
      }),
    });
    punchService.loadToday.mockReturnValue(of(today(['Entry'])));

    await clickEntry(fixture);
    expect(text(fixture)).toContain('geolocation.error.LocationNoticeRequired');

    await clickEntry(fixture);

    expect(noticeDialog(fixture)).not.toBeNull();
    expect(punchService.register).toHaveBeenCalledTimes(1);
  });

  it('keeps the punch button usable after the site rejects the location', async () => {
    const { fixture, punchService } = await render({
      settings: settings('Enforce'),
      registerError: new HttpErrorResponse({
        status: 400,
        error: { errors: [{ field: 'LocationOutsideSite', message: 'Outside' }] },
      }),
    });

    await clickEntry(fixture);

    expect(punchService.register).toHaveBeenCalledWith('Entry', POSITION);
    expect(text(fixture)).toContain('geolocation.error.LocationOutsideSite');
    expect(punchService.loadToday).toHaveBeenCalledTimes(2);
  });
});

describe('PunchComponent clock', () => {
  const COMPUTER_NOW = new Date('2026-12-29T09:00:00Z');

  beforeEach(() => {
    vi.useFakeTimers();
    vi.setSystemTime(COMPUTER_NOW);
  });

  afterEach(() => vi.useRealTimers());

  function renderClock(...responses: TodayPunches[]): ComponentFixture<PunchComponent> {
    const loadToday = vi.fn();
    responses.forEach((response) => loadToday.mockReturnValueOnce(of(response)));
    TestBed.configureTestingModule({
      imports: [PunchComponent],
      providers: [
        provideTranslateService(),
        useWorkTimeZone(),
        {
          provide: PunchService,
          useValue: { loadToday, register: vi.fn(() => of(punch('Entry'))) },
        },
        { provide: GeolocationApiService, useValue: { getSettings: () => of(settings('Off')) } },
        { provide: DeviceLocationService, useValue: {} },
      ],
    });
    const fixture = TestBed.createComponent(PunchComponent);
    fixture.detectChanges();
    return fixture;
  }

  function clock(fixture: ComponentFixture<PunchComponent>): string {
    fixture.detectChanges();
    return (fixture.nativeElement as HTMLElement).querySelector('.punch-clock')?.textContent?.trim() ?? '';
  }

  function at(serverTime: string, punches: Punch[] = []): TodayPunches {
    return { ...today(['Entry'], punches), serverTime };
  }

  it('shows the server time in the company time zone, not the computer clock', () => {
    const fixture = renderClock(at('2026-12-29T11:00:00Z'));

    expect(clock(fixture)).toBe('08:00:00');

    vi.advanceTimersByTime(3000);

    expect(clock(fixture)).toBe('08:00:03');
  });

  it('recalculates the offset with every new answer from the server', () => {
    const fixture = renderClock(
      at('2026-12-29T11:00:00Z'),
      at('2026-12-29T12:30:00Z', [punch('Entry')]),
    );
    buttonsOf(fixture)[0].click();

    expect(clock(fixture)).toBe('09:30:00');
  });

  it('shows punch times in the company time zone', () => {
    const fixture = renderClock(at('2026-12-29T11:00:00Z', [punch('Entry')]));

    expect(clock(fixture)).toBe('08:00:00');
    expect(text(fixture)).toContain('08:00');
    expect(text(fixture)).not.toContain('11:00');
  });

  it('stops the clock timer when the screen is destroyed', () => {
    const fixture = renderClock(at('2026-12-29T11:00:00Z'));
    expect(vi.getTimerCount()).toBeGreaterThan(0);

    fixture.destroy();
    vi.advanceTimersByTime(5000);

    expect(vi.getTimerCount()).toBe(0);
  });

  function buttonsOf(fixture: ComponentFixture<PunchComponent>): HTMLButtonElement[] {
    fixture.detectChanges();
    return buttons(fixture);
  }
});
