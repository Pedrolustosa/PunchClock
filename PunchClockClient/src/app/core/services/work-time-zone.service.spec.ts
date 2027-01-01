import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { environment } from '../../../environments/environment';
import { makeUser } from '../../../testing/users';
import { DEFAULT_TIME_ZONE, WorkTimeZoneService } from './work-time-zone.service';

const ME = `${environment.apiUrl}/api/users/me`;

function setup(): { service: WorkTimeZoneService; controller: HttpTestingController } {
  TestBed.configureTestingModule({
    providers: [provideHttpClient(), provideHttpClientTesting()],
  });
  return {
    service: TestBed.inject(WorkTimeZoneService),
    controller: TestBed.inject(HttpTestingController),
  };
}

describe('WorkTimeZoneService', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('uses UTC before the profile arrives', () => {
    const { service } = setup();

    expect(DEFAULT_TIME_ZONE).toBe('UTC');
    expect(service.timeZone()).toBe('UTC');
    expect(service.resolve()).toBe('UTC');
  });

  it('takes the company time zone from the profile', () => {
    const { service, controller } = setup();

    service.load();
    expect(service.timeZone()).toBe('UTC');
    controller.expectOne(ME).flush({ ...makeUser(), workTimeZone: 'America/Recife' });

    expect(service.timeZone()).toBe('America/Recife');
  });

  it('keeps the last value when the profile request fails', () => {
    const { service, controller } = setup();
    service.load();
    controller.expectOne(ME).flush({ ...makeUser(), workTimeZone: 'America/Recife' });

    service.load();
    controller.expectOne(ME).flush(null, { status: 500, statusText: 'Server Error' });

    expect(service.timeZone()).toBe('America/Recife');
  });

  it('cancels a pending load when a new one starts', () => {
    const { service, controller } = setup();

    service.load();
    service.load();
    const requests = controller.match(ME);

    expect(requests[0].cancelled).toBe(true);
    requests[1].flush({ ...makeUser(), workTimeZone: 'Asia/Tokyo' });
    expect(service.timeZone()).toBe('Asia/Tokyo');
  });

  it('lets the time zone sent with a response win on that screen', () => {
    const { service, controller } = setup();
    service.load();
    controller.expectOne(ME).flush({ ...makeUser(), workTimeZone: 'America/Recife' });

    expect(service.resolve('Asia/Tokyo')).toBe('Asia/Tokyo');
    expect(service.resolve(undefined)).toBe('America/Recife');
    expect(service.resolve('')).toBe('America/Recife');
  });

  it('goes back to UTC when the session ends', () => {
    const { service, controller } = setup();
    service.load();
    controller.expectOne(ME).flush({ ...makeUser(), workTimeZone: 'America/Recife' });

    service.reset();

    expect(service.timeZone()).toBe('UTC');
  });
});
