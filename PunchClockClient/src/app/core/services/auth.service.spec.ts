import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { makeProfile, makeSession, makeUser } from '../../../testing/users';
import { authInterceptor } from '../interceptors/auth.interceptor';
import { AuthService } from './auth.service';
import { NotificationService } from './notification.service';
import { TokenStorageService } from './token-storage.service';
import { WorkTimeZoneService } from './work-time-zone.service';

const AUTH = `${environment.apiUrl}/api/auth`;
const API = `${environment.apiUrl}/api`;
const ME = `${API}/users/me`;
const CREDENTIALS = { email: 'ana@punchclock.dev', password: 'Secret123' };

interface WorkTimeZoneStub {
  set: ReturnType<typeof vi.fn>;
  reset: ReturnType<typeof vi.fn>;
}

function setup(intercepted = false): {
  auth: AuthService;
  controller: HttpTestingController;
  storage: TokenStorageService;
  workTimeZone: WorkTimeZoneStub;
} {
  const workTimeZone: WorkTimeZoneStub = { set: vi.fn(), reset: vi.fn() };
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

function browserStorage(): string {
  return JSON.stringify({ ...localStorage }) + JSON.stringify({ ...sessionStorage });
}

async function signIn(auth: AuthService, controller: HttpTestingController): Promise<void> {
  const login = firstValueFrom(auth.login(CREDENTIALS));
  controller.expectOne(`${AUTH}/login`).flush(makeSession('access'));
  await login;
  controller.expectOne(ME).flush(makeProfile());
}

describe('AuthService', () => {
  beforeEach(() => {
    localStorage.clear();
    sessionStorage.clear();
  });

  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('keeps tokens out of localStorage after login', async () => {
    localStorage.setItem('punchclock.accessToken', 'legacy');
    localStorage.setItem('punchclock.refreshToken', 'legacy');
    const { auth, controller, storage } = setup();

    const login = firstValueFrom(auth.login(CREDENTIALS));
    const request = controller.expectOne(`${AUTH}/login`);
    expect(request.request.withCredentials).toBe(true);
    request.flush(makeSession('access'));
    await login;
    controller.expectOne(ME).flush(makeProfile());

    expect(storage.getAccessToken()).toBe('access');
    expect(auth.isAuthenticated()).toBe(true);
    expect(localStorage.getItem('punchclock.accessToken')).toBeNull();
    expect(localStorage.getItem('punchclock.refreshToken')).toBeNull();
    expect(browserStorage()).not.toContain('access');
  });

  it('keeps the name and email out of the browser storage after login', async () => {
    const { auth, controller } = setup();

    await signIn(auth, controller);

    expect(auth.currentUser()?.email).toBe('ana@punchclock.dev');
    expect(browserStorage()).not.toContain('ana@punchclock.dev');
    expect(browserStorage()).not.toContain('Ana Souza');
    expect(localStorage.length).toBe(0);
    expect(sessionStorage.length).toBe(0);
  });

  it('removes the profile an older version left in localStorage', () => {
    localStorage.setItem('punchclock.user', JSON.stringify(makeUser()));

    const { auth } = setup();

    expect(localStorage.getItem('punchclock.user')).toBeNull();
    expect(auth.currentUser()).toBeNull();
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
    controller.expectOne(ME).flush(makeProfile());
  });

  it('restores the user from the refresh cookie and the profile on reload', async () => {
    const { auth, controller, workTimeZone } = setup();

    const restored = auth.restoreSession();
    await Promise.resolve();
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('restored'));
    await Promise.resolve();
    controller.expectOne(ME).flush(makeProfile({ fullName: 'Ana Souza Lima' }));
    await restored;

    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.currentUser()).toEqual({ ...makeUser(), fullName: 'Ana Souza Lima' });
    expect(workTimeZone.set).toHaveBeenCalledWith('America/Recife');
    expect(browserStorage()).not.toContain('ana@punchclock.dev');
  });

  it('waits for the profile before the restore is done', async () => {
    const { auth, controller } = setup();
    let done = false;

    const restored = auth.restoreSession().then(() => {
      done = true;
    });
    await Promise.resolve();
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('restored'));
    await Promise.resolve();
    await Promise.resolve();

    expect(done).toBe(false);
    controller.expectOne(ME).flush(makeProfile());
    await restored;
    expect(done).toBe(true);
  });

  it('keeps the signed-in user when the profile cannot be loaded', async () => {
    const { auth, controller } = setup();

    const restored = auth.restoreSession();
    await Promise.resolve();
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('restored'));
    await Promise.resolve();
    controller.expectOne(ME).flush(null, { status: 500, statusText: 'Server Error' });
    await restored;

    expect(auth.isAuthenticated()).toBe(true);
    expect(auth.currentUser()?.email).toBe('ana@punchclock.dev');
  });

  it('stays signed out when the refresh cookie is missing or rejected', async () => {
    const { auth, controller } = setup();

    const restored = auth.restoreSession();
    await Promise.resolve();
    controller
      .expectOne(`${AUTH}/refresh-token`)
      .flush(null, { status: 401, statusText: 'Unauthorized' });
    await restored;

    expect(auth.isAuthenticated()).toBe(false);
    expect(auth.hasSession()).toBe(false);
    expect(auth.currentUser()).toBeNull();
    controller.expectNone(ME);
  });

  it('sends a revoked session back to login after one refresh attempt', async () => {
    const { auth, controller } = setup(true);
    const navigate = vi.spyOn(TestBed.inject(Router), 'navigate').mockResolvedValue(true);
    await signIn(auth, controller);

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

  it('revokes the cookie session on logout and forgets the user', async () => {
    const { auth, controller, workTimeZone } = setup();
    await signIn(auth, controller);

    const logout = firstValueFrom(auth.logout(), { defaultValue: undefined });
    const request = controller.expectOne(`${AUTH}/logout`);
    expect(request.request.withCredentials).toBe(true);
    expect(request.request.headers.has('Authorization')).toBe(false);
    request.flush(null, { status: 204, statusText: 'No Content' });
    await logout;

    expect(auth.isAuthenticated()).toBe(false);
    expect(auth.hasSession()).toBe(false);
    expect(auth.currentUser()).toBeNull();
    expect(workTimeZone.reset).toHaveBeenCalled();
    expect(browserStorage()).toBe('{}{}');
  });

  it('drops a profile request still pending when the session ends', async () => {
    const { auth, controller } = setup();
    const login = firstValueFrom(auth.login(CREDENTIALS));
    controller.expectOne(`${AUTH}/login`).flush(makeSession('access'));
    await login;
    const profile = controller.expectOne(ME);

    auth.forceLogout();

    expect(profile.cancelled).toBe(true);
    expect(auth.currentUser()).toBeNull();
  });

  it('loads the company time zone when a session starts and resets it when it ends', async () => {
    const { auth, controller, workTimeZone } = setup();
    await signIn(auth, controller);

    expect(workTimeZone.set).toHaveBeenCalledTimes(1);

    const refreshed = firstValueFrom(auth.refreshTokens());
    controller.expectOne(`${AUTH}/refresh-token`).flush(makeSession('fresh'));
    await refreshed;
    controller.expectOne(ME).flush(makeProfile({ workTimeZone: 'Asia/Tokyo' }));

    expect(workTimeZone.set).toHaveBeenLastCalledWith('Asia/Tokyo');

    auth.forceLogout();

    expect(workTimeZone.reset).toHaveBeenCalled();
  });
});
