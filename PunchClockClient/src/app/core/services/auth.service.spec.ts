import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { makeSession, makeUser } from '../../../testing/users';
import { authInterceptor } from '../interceptors/auth.interceptor';
import { AuthService } from './auth.service';
import { NotificationService } from './notification.service';
import { TokenStorageService } from './token-storage.service';
import { WorkTimeZoneService } from './work-time-zone.service';

const AUTH = `${environment.apiUrl}/api/auth`;
const API = `${environment.apiUrl}/api`;

interface WorkTimeZoneStub {
  load: ReturnType<typeof vi.fn>;
  reset: ReturnType<typeof vi.fn>;
}

function setup(intercepted = false): {
  auth: AuthService;
  controller: HttpTestingController;
  storage: TokenStorageService;
  workTimeZone: WorkTimeZoneStub;
} {
  const workTimeZone: WorkTimeZoneStub = { load: vi.fn(), reset: vi.fn() };
  TestBed.configureTestingModule({
    providers: [
      intercepted ? provideHttpClient(withInterceptors([authInterceptor])) : provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([{ path: 'login', children: [] }]),
      { provide: NotificationService, useValue: { stopPolling: vi.fn() } },
      { provide: WorkTimeZoneService, useValue: workTimeZone },
    ],
  });
  return {
    auth: TestBed.inject(AuthService),
    controller: TestBed.inject(HttpTestingController),
    storage: TestBed.inject(TokenStorageService),
    workTimeZone,
  };
}

describe('AuthService', () => {
  beforeEach(() => localStorage.clear());

  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('keeps tokens out of localStorage after login', async () => {
    localStorage.setItem('punchclock.accessToken', 'legacy');
    localStorage.setItem('punchclock.refreshToken', 'legacy');
    const { auth, controller, storage } = setup();

    const login = firstValueFrom(auth.login({ email: 'ana@punchclock.dev', password: 'Secret123' }));
    const request = controller.expectOne(`${AUTH}/login`);
    expect(request.request.withCredentials).toBe(true);
    request.flush(makeSession('access'));
    await login;

    expect(storage.getAccessToken()).toBe('access');
    expect(auth.isAuthenticated()).toBe(true);
    expect(localStorage.getItem('punchclock.accessToken')).toBeNull();
    expect(localStorage.getItem('punchclock.refreshToken')).toBeNull();
    expect(Object.values({ ...localStorage }).join()).not.toContain('access');
  });

  it('shares one refresh request between concurrent callers', async () => {
    const { auth, controller } = setup();

    const first = firstValueFrom(auth.refreshTokens());
    const second = firstValueFrom(auth.refreshTokens());
    await Promise.resolve();
    const request = controller.expectOne(`${AUTH}/refresh-token`);
    expect(request.request.body).toBeNull();
    expect(request.request.withCredentials).toBe(true);
    request.flush(makeSession('fresh'));

    await expect(first).resolves.toMatchObject({ accessToken: 'fresh' });
    await expect(second).resolves.toMatchObject({ accessToken: 'fresh' });
  });

  it('restores the session from the refresh cookie on startup', async () => {
    localStorage.setItem('punchclock.user', JSON.stringify(makeUser()));
    const { auth, controller } = setup();

    const restored = auth.restoreSession();
    await Promise.resolve();
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('restored'));
    await restored;

    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.currentUser()?.email).toBe('ana@punchclock.dev');
  });

  it('clears the stored profile when the refresh cookie is rejected', async () => {
    localStorage.setItem('punchclock.user', JSON.stringify(makeUser()));
    const { auth, controller } = setup();

    const restored = auth.restoreSession();
    await Promise.resolve();
    controller
      .expectOne(`${AUTH}/refresh-token`)
      .flush(null, { status: 401, statusText: 'Unauthorized' });
    await restored;

    expect(auth.isAuthenticated()).toBe(false);
    expect(auth.currentUser()).toBeNull();
    expect(localStorage.getItem('punchclock.user')).toBeNull();
  });

  it('sends a revoked session back to login after one refresh attempt', async () => {
    const { auth, controller } = setup(true);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    const login = firstValueFrom(auth.login({ email: 'ana@punchclock.dev', password: 'Secret123' }));
    controller.expectOne(`${AUTH}/login`).flush(makeSession('revoked'));
    await login;

    const http = TestBed.inject(HttpClient);
    const first = firstValueFrom(http.get(`${API}/users/me`));
    const second = firstValueFrom(http.get(`${API}/punches/today`));
    controller.expectOne(`${API}/users/me`).flush(null, { status: 401, statusText: 'Unauthorized' });
    controller.expectOne(`${API}/punches/today`).flush(null, { status: 401, statusText: 'Unauthorized' });
    await Promise.resolve();
    controller
      .expectOne(`${AUTH}/refresh-token`)
      .flush(null, { status: 401, statusText: 'Unauthorized' });

    await expect(first).rejects.toMatchObject({ status: 401 });
    await expect(second).rejects.toMatchObject({ status: 401 });
    expect(auth.hasSession()).toBe(false);
    expect(auth.isAuthenticated()).toBe(false);
    expect(navigate).toHaveBeenCalledTimes(1);
    expect(navigate).toHaveBeenCalledWith(['/login']);
    controller.expectNone(() => true);
  });

  it('skips the refresh call when nobody signed in', async () => {
    const { auth, controller } = setup();

    await auth.restoreSession();

    controller.expectNone(`${AUTH}/refresh-token`);
    expect(auth.isAuthenticated()).toBe(false);
  });

  it('revokes the cookie session on logout and forgets the user', async () => {
    const { auth, controller } = setup();
    const login = firstValueFrom(auth.login({ email: 'ana@punchclock.dev', password: 'Secret123' }));
    controller.expectOne(`${AUTH}/login`).flush(makeSession('access'));
    await login;

    const logout = firstValueFrom(auth.logout(), { defaultValue: undefined });
    const request = controller.expectOne(`${AUTH}/logout`);
    expect(request.request.withCredentials).toBe(true);
    expect(request.request.headers.has('Authorization')).toBe(false);
    request.flush(null, { status: 204, statusText: 'No Content' });
    await logout;

    expect(auth.isAuthenticated()).toBe(false);
    expect(auth.currentUser()).toBeNull();
  });

  it('loads the company time zone when a session starts and resets it when it ends', async () => {
    const { auth, controller, workTimeZone } = setup();
    const login = firstValueFrom(auth.login({ email: 'ana@punchclock.dev', password: 'Secret123' }));
    controller.expectOne(`${AUTH}/login`).flush(makeSession('access'));
    await login;

    expect(workTimeZone.load).toHaveBeenCalledTimes(1);

    const refreshed = firstValueFrom(auth.refreshTokens());
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('fresh'));
    await refreshed;

    expect(workTimeZone.load).toHaveBeenCalledTimes(2);

    auth.forceLogout();

    expect(workTimeZone.reset).toHaveBeenCalled();
  });
});
