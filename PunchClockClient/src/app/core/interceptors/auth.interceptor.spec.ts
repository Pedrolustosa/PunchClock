import { HttpClient, provideHttpClient, withInterceptors } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import { Subject, firstValueFrom } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthResponse } from '../models/auth.model';
import { AuthService } from '../services/auth.service';
import { TokenStorageService } from '../services/token-storage.service';
import { makeSession } from '../../../testing/users';
import { authInterceptor } from './auth.interceptor';

const API = `${environment.apiUrl}/api`;

describe('authInterceptor', () => {
  let http: HttpClient;
  let controller: HttpTestingController;
  let storage: TokenStorageService;
  let refresh: Subject<AuthResponse>;
  let auth: {
    hasSession: ReturnType<typeof vi.fn>;
    refreshTokens: ReturnType<typeof vi.fn>;
    forceLogout: ReturnType<typeof vi.fn>;
  };

  beforeEach(() => {
    refresh = new Subject<AuthResponse>();
    auth = {
      hasSession: vi.fn(() => true),
      refreshTokens: vi.fn(() => refresh),
      forceLogout: vi.fn(),
    };
    TestBed.configureTestingModule({
      providers: [
        provideHttpClient(withInterceptors([authInterceptor])),
        provideHttpClientTesting(),
        { provide: AuthService, useValue: auth },
      ],
    });
    http = TestBed.inject(HttpClient);
    controller = TestBed.inject(HttpTestingController);
    storage = TestBed.inject(TokenStorageService);
    storage.saveAccessToken('expired');
  });

  afterEach(() => controller.verify());

  it('sends the access token to the API', async () => {
    const response = firstValueFrom(http.get(`${API}/punches/today`));

    const request = controller.expectOne(`${API}/punches/today`);
    expect(request.request.headers.get('Authorization')).toBe('Bearer expired');
    request.flush({ ok: true });

    await expect(response).resolves.toEqual({ ok: true });
  });

  it('retries concurrent requests with the refreshed token after a 401', async () => {
    const first = firstValueFrom(http.get(`${API}/punches/today`));
    const second = firstValueFrom(http.get(`${API}/schedules/me`));

    controller.expectOne(`${API}/punches/today`).flush(null, { status: 401, statusText: 'Unauthorized' });
    controller.expectOne(`${API}/schedules/me`).flush(null, { status: 401, statusText: 'Unauthorized' });
    refresh.next(makeSession('fresh'));
    refresh.complete();

    const retries = controller.match((request) => request.headers.get('Authorization') === 'Bearer fresh');
    expect(retries.map((request) => request.request.url).sort()).toEqual([
      `${API}/punches/today`,
      `${API}/schedules/me`,
    ]);
    retries.forEach((request) => request.flush({ url: request.request.url }));

    await expect(first).resolves.toEqual({ url: `${API}/punches/today` });
    await expect(second).resolves.toEqual({ url: `${API}/schedules/me` });
    expect(auth.refreshTokens).toHaveBeenCalledTimes(2);
    expect(auth.forceLogout).not.toHaveBeenCalled();
  });

  it('logs out when the refresh fails', async () => {
    const response = firstValueFrom(http.get(`${API}/punches/today`));

    controller.expectOne(`${API}/punches/today`).flush(null, { status: 401, statusText: 'Unauthorized' });
    refresh.error(new Error('refresh failed'));

    await expect(response).rejects.toThrow('refresh failed');
    expect(auth.forceLogout).toHaveBeenCalledTimes(1);
  });

  it('logs out once and sends nothing else when the refresh fails for concurrent requests', async () => {
    auth.forceLogout.mockImplementation(() => auth.hasSession.mockReturnValue(false));
    const first = firstValueFrom(http.get(`${API}/punches/today`));
    const second = firstValueFrom(http.get(`${API}/schedules/me`));

    controller.expectOne(`${API}/punches/today`).flush(null, { status: 401, statusText: 'Unauthorized' });
    controller.expectOne(`${API}/schedules/me`).flush(null, { status: 401, statusText: 'Unauthorized' });
    refresh.error(new Error('refresh failed'));

    await expect(first).rejects.toThrow('refresh failed');
    await expect(second).rejects.toThrow('refresh failed');
    expect(auth.forceLogout).toHaveBeenCalledTimes(1);
    controller.expectNone(() => true);
  });

  it('logs out without refreshing again when the retried request is still unauthorized', async () => {
    const response = firstValueFrom(http.get(`${API}/users/me`));

    controller.expectOne(`${API}/users/me`).flush(null, { status: 401, statusText: 'Unauthorized' });
    refresh.next(makeSession('fresh'));
    refresh.complete();
    controller.expectOne(`${API}/users/me`).flush(null, { status: 401, statusText: 'Unauthorized' });

    await expect(response).rejects.toMatchObject({ status: 401 });
    expect(auth.refreshTokens).toHaveBeenCalledTimes(1);
    expect(auth.forceLogout).toHaveBeenCalledTimes(1);
    controller.expectNone(() => true);
  });

  it('keeps the session when the retried request fails for another reason', async () => {
    const response = firstValueFrom(http.get(`${API}/users/me`));

    controller.expectOne(`${API}/users/me`).flush(null, { status: 401, statusText: 'Unauthorized' });
    refresh.next(makeSession('fresh'));
    refresh.complete();
    controller.expectOne(`${API}/users/me`).flush(null, { status: 403, statusText: 'Forbidden' });

    await expect(response).rejects.toMatchObject({ status: 403 });
    expect(auth.forceLogout).not.toHaveBeenCalled();
  });

  it('does not refresh without a session', async () => {
    auth.hasSession.mockReturnValue(false);
    const response = firstValueFrom(http.get(`${API}/punches/today`));

    controller.expectOne(`${API}/punches/today`).flush(null, { status: 401, statusText: 'Unauthorized' });

    await expect(response).rejects.toMatchObject({ status: 401 });
    expect(auth.refreshTokens).not.toHaveBeenCalled();
  });

  it('leaves session endpoints and other hosts untouched', () => {
    http.post(`${API}/auth/refresh-token`, null).subscribe({ error: () => undefined });
    http.get('https://example.test/api/data').subscribe();

    const sessionRequest = controller.expectOne(`${API}/auth/refresh-token`);
    const foreignRequest = controller.expectOne('https://example.test/api/data');
    expect(sessionRequest.request.headers.has('Authorization')).toBe(false);
    expect(foreignRequest.request.headers.has('Authorization')).toBe(false);
    sessionRequest.flush(null, { status: 401, statusText: 'Unauthorized' });
    foreignRequest.flush({});
    expect(auth.refreshTokens).not.toHaveBeenCalled();
  });
});
