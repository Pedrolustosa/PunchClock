import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree, provideRouter } from '@angular/router';
import { Observable, firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthService } from '../services/auth.service';
import { registrationGuard } from './registration.guard';

const STATUS_URL = `${environment.apiUrl}/api/auth/registration-status`;

function setup(): HttpTestingController {
  TestBed.configureTestingModule({
    providers: [provideRouter([]), provideHttpClient(), provideHttpClientTesting()],
  });
  return TestBed.inject(HttpTestingController);
}

function run(): Promise<boolean | UrlTree> {
  const result = TestBed.runInInjectionContext(() =>
    registrationGuard({} as ActivatedRouteSnapshot, {} as RouterStateSnapshot),
  ) as Observable<boolean | UrlTree>;
  return firstValueFrom(result);
}

function path(result: boolean | UrlTree): string | boolean {
  return result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : result;
}

describe('registrationGuard', () => {
  afterEach(() => TestBed.resetTestingModule());

  it('opens the register page when public registration is enabled', async () => {
    const http = setup();
    const result = run();
    http.expectOne(STATUS_URL).flush({ enabled: true });
    expect(await result).toBe(true);
  });

  it('sends visitors back to login when registration is disabled', async () => {
    const http = setup();
    const result = run();
    http.expectOne(STATUS_URL).flush({ enabled: false });
    expect(path(await result)).toBe('/login');
  });

  it('treats a failed status check as disabled', async () => {
    const http = setup();
    const enabled = firstValueFrom(TestBed.inject(AuthService).registrationEnabled());
    http.expectOne(STATUS_URL).flush(null, { status: 500, statusText: 'Server Error' });
    expect(await enabled).toBe(false);
  });
});
