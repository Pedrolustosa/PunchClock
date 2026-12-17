import { HttpErrorResponse, HttpInterceptorFn, HttpRequest } from '@angular/common/http';
import { inject } from '@angular/core';
import { catchError, switchMap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthService } from '../services/auth.service';
import { TokenStorageService } from '../services/token-storage.service';

const PUBLIC_ENDPOINTS = ['/api/auth/login', '/api/auth/register', '/api/auth/refresh-token'];

function isPublicEndpoint(url: string): boolean {
  return PUBLIC_ENDPOINTS.some((endpoint) => url.startsWith(`${environment.apiUrl}${endpoint}`));
}

function withToken(request: HttpRequest<unknown>, token: string | null): HttpRequest<unknown> {
  return token ? request.clone({ setHeaders: { Authorization: `Bearer ${token}` } }) : request;
}

export const authInterceptor: HttpInterceptorFn = (request, next) => {
  if (!request.url.startsWith(environment.apiUrl) || isPublicEndpoint(request.url)) {
    return next(request);
  }

  const authService = inject(AuthService);
  const storage = inject(TokenStorageService);

  return next(withToken(request, storage.getAccessToken())).pipe(
    catchError((error: unknown) => {
      const isUnauthorized = error instanceof HttpErrorResponse && error.status === 401;
      if (!isUnauthorized || !storage.getRefreshToken()) {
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
