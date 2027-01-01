import { TestBed } from '@angular/core/testing';
import { DEFAULT_TIME_ZONE, WorkTimeZoneService } from './work-time-zone.service';

function setup(): WorkTimeZoneService {
  TestBed.configureTestingModule({});
  return TestBed.inject(WorkTimeZoneService);
}

describe('WorkTimeZoneService', () => {
  it('uses UTC before the profile arrives', () => {
    const service = setup();

    expect(DEFAULT_TIME_ZONE).toBe('UTC');
    expect(service.timeZone()).toBe('UTC');
    expect(service.resolve()).toBe('UTC');
  });

  it('takes the company time zone it is given', () => {
    const service = setup();

    service.set('America/Recife');

    expect(service.timeZone()).toBe('America/Recife');
  });

  it('keeps the last value when no time zone comes', () => {
    const service = setup();
    service.set('America/Recife');

    service.set(undefined);
    service.set(null);
    service.set('');

    expect(service.timeZone()).toBe('America/Recife');
  });

  it('lets the time zone sent with a response win on that screen', () => {
    const service = setup();
    service.set('America/Recife');

    expect(service.resolve('Asia/Tokyo')).toBe('Asia/Tokyo');
    expect(service.resolve(undefined)).toBe('America/Recife');
    expect(service.resolve('')).toBe('America/Recife');
  });

  it('goes back to UTC when the session ends', () => {
    const service = setup();
    service.set('America/Recife');

    service.reset();

    expect(service.timeZone()).toBe('UTC');
  });
});
