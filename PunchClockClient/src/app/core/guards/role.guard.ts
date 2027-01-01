import { inject } from '@angular/core';
import { CanActivateFn, Router } from '@angular/router';
import { UserRole } from '../models/user.model';
import { AuthService } from '../services/auth.service';

export const roleGuard: CanActivateFn = async (route) => {
  const authService = inject(AuthService);
  const router = inject(Router);
  await authService.whenReady();

  if (!authService.isAuthenticated()) {
    return router.createUrlTree(['/login']);
  }

  const allowedRoles = (route.data['roles'] as UserRole[] | undefined) ?? [];
  const userRoles = authService.currentUser()?.roles ?? [];
  const isAllowed =
    allowedRoles.length === 0 || allowedRoles.some((role) => userRoles.includes(role));

  return isAllowed ? true : router.createUrlTree(['/profile']);
};
