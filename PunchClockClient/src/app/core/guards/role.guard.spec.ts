import { TestBed } from '@angular/core/testing';
import { ActivatedRouteSnapshot, Router, RouterStateSnapshot, UrlTree, provideRouter } from '@angular/router';
import { UserRole } from '../models/user.model';
import { AuthService } from '../services/auth.service';
import { makeUser } from '../../../testing/users';
import { roleGuard } from './role.guard';

function run(
  authenticated: boolean,
  userRoles: UserRole[],
  allowed: UserRole[] | undefined,
): boolean | UrlTree {
  TestBed.configureTestingModule({
    providers: [
      provideRouter([]),
      {
        provide: AuthService,
        useValue: {
          isAuthenticated: () => authenticated,
          currentUser: () => (authenticated ? makeUser(userRoles) : null),
        },
      },
    ],
  });
  const route = { data: allowed ? { roles: allowed } : {} } as unknown as ActivatedRouteSnapshot;
  return TestBed.runInInjectionContext(
    () => roleGuard(route, {} as RouterStateSnapshot) as boolean | UrlTree,
  );
}

function path(result: boolean | UrlTree): string | boolean {
  return result instanceof UrlTree ? TestBed.inject(Router).serializeUrl(result) : result;
}

describe('roleGuard', () => {
  it('sends anonymous visitors to the login page', () => {
    expect(path(run(false, [], ['Admin']))).toBe('/login');
  });

  it('lets a user with an allowed role in', () => {
    expect(run(true, ['Manager'], ['Admin', 'Manager'])).toBe(true);
  });

  it('redirects a user without the role to the profile', () => {
    expect(path(run(true, ['User'], ['Admin']))).toBe('/profile');
  });

  it('allows any signed-in user when the route lists no roles', () => {
    expect(run(true, ['User'], undefined)).toBe(true);
  });
});
