import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthService } from '../services/auth.service';
import { TokenStorageService } from '../services/token-storage.service';

const API_PREFIX = `${environment.apiUrl}/api/`;
const SESSION_ENDPOINTS = ['auth/login', 'auth/register', 'auth/refresh-token', 'auth/logout'];

function isApiRequest(url: string): boolean {
  return url.startsWith(API_PREFIX);
}

function isSessionEndpoint(url: string): boolean {
  return SESSION_ENDPOINTS.some((endpoint) => url.startsWith(`${API_PREFIX}${endpoint}`));
}

function withToken(request: HttpRequest<unknown>, token: string | null): HttpRequest<unknown> {
  return token ? request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : request;
}

export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!isApiRequest(request.url) || isSessionEndpoint(request.url)) {
    return next(request);
  }

  const authService = inject(AuthService);
  const storage = inject(TokenStorageService);

  return next(withToken(request, storage.getAccessToken())).pipe(
    catchError((error: unknown) => {
      const isUnauthorized = error instanceof HttpErrorResponse && error.status === 401;
      if (!isUnauthorized || !authService.hasSession()) {
        return throwError(() => error);
      }
      return authService.refreshTokens().pipe(
        catchError((refreshError: unknown) => {
          authService.forceLogout();
          return throwError(() => refreshError);
        }),
        switchMap((response) => next(withToken(request, response.accessToken))),
      );
    }),
  );
};
