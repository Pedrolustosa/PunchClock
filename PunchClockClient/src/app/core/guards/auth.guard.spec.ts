import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  GuardResult,
  MaybeAsync,
  Router,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';
import { environment } from '../../../environments/environment';
import { makeProfile, makeSession } from '../../../testing/users';
import { AuthService } from '../services/auth.service';
import { NotificationService } from '../services/notification.service';
import { authGuard } from './auth.guard';
import { guestGuard } from './guest.guard';
import { roleGuard } from './role.guard';

const AUTH = `${environment.apiUrl}/api/auth`;
const ME = `${environment.apiUrl}/api/users/me`;

function setup(): { auth: AuthService; controller: HttpTestingController } {
  TestBed.configureTestingModule({
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([]),
      { provide: NotificationService, useValue: { stopPolling: vi.fn() } },
    ],
  });
  return { auth: TestBed.inject(AuthService), controller: TestBed.inject(HttpTestingController) };
}

function guard(run: () => MaybeAsync<GuardResult>): Promise<GuardResult> {
  return TestBed.runInInjectionContext(() => Promise.resolve(run() as Promise<GuardResult>));
}

function path(result: GuardResult): string | boolean {
  return result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : (result as boolean);
}

const ROUTE = { data: { roles: ['Employee'] } } as unknown as ActivatedRouteSnapshot;
const STATE = {} as RouterStateSnapshot;

describe('session guards', () => {
  afterEach(() => TestBed.inject(HttpTestingController).verify());

  it('wait for the session restore before deciding', async () => {
    const { auth, controller } = setup();
    const decisions: (string | boolean)[] = [];

    void auth.restoreSession();
    const checks = [
      guard(() => authGuard(ROUTE, STATE)),
      guard(() => roleGuard(ROUTE, STATE)),
      guard(() => guestGuard(ROUTE, STATE)),
    ].map((check) => check.then((result) => decisions.push(path(result))));
    await Promise.resolve();
    const refresh = controller.expectOne(`${AUTH}/refresh-token`);
    await new Promise((resolve) => setTimeout(resolve, 20));

    expect(decisions).toEqual([]);
    refresh.flush(makeSession('restored'));
    await Promise.resolve();
    controller.expectOne(ME).flush(makeProfile());
    await Promise.all(checks);

    expect(decisions).toEqual([true, true, '/dashboard']);
  });

  it('send the visitor to login when the refresh cookie is rejected', async () => {
    const { auth, controller } = setup();

    void auth.restoreSession();
    const checks = Promise.all([
      guard(() => authGuard(ROUTE, STATE)),
      guard(() => roleGuard(ROUTE, STATE)),
      guard(() => guestGuard(ROUTE, STATE)),
    ]);
    await Promise.resolve();
    controller
      .expectOne(`${AUTH}/refresh-token`)
      .flush(null, { status: 401, statusText: 'Unauthorized' });

    expect((await checks).map(path)).toEqual(['/login', '/login', true]);
  });
});
