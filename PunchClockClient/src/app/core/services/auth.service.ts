import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import { Observable, catchError, finalize, map, of, shareReplay, tap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthResponse, LoginRequest, RegisterRequest } from '../models/auth.model';
import { User } from '../models/user.model';
import { NotificationService } from './notification.service';
import { TokenStorageService } from './token-storage.service';

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly storage = inject(TokenStorageService);
  private readonly notifications = inject(NotificationService);
  private readonly baseUrl = `${environment.apiUrl}/api/auth`;
  private readonly userState = signal<User | null>(this.storage.getUser());
  private refreshInFlight: Observable<AuthResponse> | null = null;

  readonly currentUser = this.userState.asReadonly();

  isAuthenticated(): boolean {
    return this.storage.getAccessToken() !== null;
  }

  login(payload: LoginRequest): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${this.baseUrl}/login`, payload)
      .pipe(tap((response) => this.startSession(response)));
  }

  register(payload: RegisterRequest): Observable<User> {
    return this.http.post<User>(`${this.baseUrl}/register`, payload);
  }

  refreshTokens(): Observable<AuthResponse> {
    const refreshToken = this.storage.getRefreshToken();
    if (!refreshToken) {
      return throwError(() => new Error('Missing refresh token'));
    }
    if (!this.refreshInFlight) {
      this.refreshInFlight = this.http
        .post<AuthResponse>(`${this.baseUrl}/refresh-token`, { refreshToken })
        .pipe(
          tap((response) => this.startSession(response)),
          finalize(() => {
            this.refreshInFlight = null;
          }),
          shareReplay({ bufferSize: 1, refCount: false }),
        );
    }
    return this.refreshInFlight;
  }

  logout(): Observable<void> {
    this.notifications.stopPolling();
    const refreshToken = this.storage.getRefreshToken();
    const request$ = refreshToken
      ? this.http.post<void>(`${this.baseUrl}/logout`, { refreshToken })
      : of(undefined);
    return request$.pipe(
      catchError(() => of(undefined)),
      map(() => undefined),
      finalize(() => this.forceLogout()),
    );
  }

  forceLogout(): void {
    this.notifications.stopPolling();
    this.storage.clear();
    this.userState.set(null);
    void this.router.navigate(['/login']);
  }

  setUser(user: User): void {
    this.storage.saveUser(user);
    this.userState.set(user);
  }

  private startSession(response: AuthResponse): void {
    this.storage.saveTokens(response.accessToken, response.refreshToken);
    this.setUser(response.user);
  }
}
