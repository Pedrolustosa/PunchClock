import { TestBed } from '@angular/core/testing';
import {
  ActivatedRouteSnapshot,
  GuardResult,
  Router,
  RouterStateSnapshot,
  UrlTree,
  provideRouter,
} from '@angular/router';
import { UserRole } from '../models/user.model';
import { AuthService } from '../services/auth.service';
import { makeUser } from '../../../testing/users';
import { roleGuard } from './role.guard';

function run(
  authenticated: boolean,
  userRoles: UserRole[],
  allowed: UserRole[] | undefined,
): Promise<GuardResult> {
  TestBed.resetTestingModule();
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      {
        provide: AuthService,
        useValue: {
          whenReady: () => Promise.resolve(),
          isAuthenticated: () => authenticated,
          currentUser: () => (authenticated ? makeUser(userRoles) : null),
        },
      },
    ],
  });
  const route = { data: allowed ? { roles: allowed } : {} } as unknown as ActivatedRouteSnapshot;
  return TestBed.runInInjectionContext(
    () => roleGuard(route, {} as RouterStateSnapshot) as Promise<GuardResult>,
  );
}

async function path(result: Promise<GuardResult>): Promise<string | boolean> {
  const value = await result;
  return value instanceof UrlTree ? TestBed.inject(Router).serializeUrl(value) : (value as boolean);
}

describe('roleGuard', () => {
  it('sends anonymous visitors to the login page', async () => {
    expect(await path(run(false, [], ['Admin']))).toBe('/login');
  });

  it('lets a user with an allowed role in', async () => {
    expect(await path(run(true, ['Manager'], ['Admin', 'Manager']))).toBe(true);
  });

  it('redirects a user without the role to the profile', async () => {
    expect(await path(run(true, ['Employee'], ['Admin']))).toBe('/profile');
  });

  it('lets HR into company-wide routes but not admin-only ones', async () => {
    expect(await path(run(true, ['HR', 'Employee'], ['Admin', 'HR']))).toBe(true);
    expect(await path(run(true, ['HR', 'Employee'], ['Admin']))).toBe('/profile');
  });

  it('allows any signed-in user when the route lists no roles', async () => {
    expect(await path(run(true, ['Employee'], undefined))).toBe(true);
  });
});
