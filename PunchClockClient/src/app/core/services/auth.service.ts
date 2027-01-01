import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Router } from '@angular/router';
import {
  Observable,
  Subscription,
  catchError,
  defer,
  finalize,
  firstValueFrom,
  from,
  map,
  of,
  shareReplay,
  tap,
} from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  AuthResponse,
  LoginRequest,
  RegisterRequest,
  RegistrationResult,
  RegistrationStatusResponse,
} from '../models/auth.model';
import { Profile } from '../models/profile.model';
import { User } from '../models/user.model';
import { NotificationService } from './notification.service';
import { TokenStorageService } from './token-storage.service';
import { WorkTimeZoneService } from './work-time-zone.service';

const REFRESH_LOCK = 'punchclock.refresh';
const WITH_COOKIES = { withCredentials: true };

@Injectable({ providedIn: 'root' })
export class AuthService {
  private readonly http = inject(HttpClient);
  private readonly router = inject(Router);
  private readonly storage = inject(TokenStorageService);
  private readonly notifications = inject(NotificationService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly baseUrl = `${environment.apiUrl}/api/auth`;
  private readonly profileUrl = `${environment.apiUrl}/api/users/me`;
  private readonly userState = signal<User | null>(null);
  private refreshInFlight: Observable<AuthResponse> | null = null;
  private profileRequest: Subscription | null = null;
  private profileLoaded: Promise<void> = Promise.resolve();
  private ready: Promise<void> = Promise.resolve();

  readonly currentUser = this.userState.asReadonly();

  isAuthenticated(): boolean {
    return this.storage.getAccessToken() !== null;
  }

  hasSession(): boolean {
    return this.userState() !== null;
  }

  whenReady(): Promise<void> {
    return this.ready;
  }

  restoreSession(): Promise<void> {
    this.ready = firstValueFrom(this.refreshTokens()).then(
      () => this.profileLoaded,
      () => this.clearSession(),
    );
    return this.ready;
  }

  login(payload: LoginRequest): Observable<AuthResponse> {
    return this.http
      .post<AuthResponse>(`${this.baseUrl}/login`, payload, WITH_COOKIES)
      .pipe(tap((response) => this.startSession(response)));
  }

  register(payload: RegisterRequest): Observable<RegistrationResult> {
    return this.http.post<RegistrationResult>(`${this.baseUrl}/register`, payload);
  }

  registrationEnabled(): Observable<boolean> {
    return this.http.get<RegistrationStatusResponse>(`${this.baseUrl}/registration-status`).pipe(
      map((response) => response.enabled === true),
      catchError(() => of(false)),
    );
  }

  refreshTokens(): Observable<AuthResponse> {
    if (!this.refreshInFlight) {
      this.refreshInFlight = defer(() => from(this.withRefreshLock(() => this.requestRefresh()))).pipe(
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
    return this.http.post<void>(`${this.baseUrl}/logout`, null, WITH_COOKIES).pipe(
      catchError(() => of(undefined)),
      map(() => undefined),
      finalize(() => this.forceLogout()),
    );
  }

  forceLogout(): void {
    this.clearSession();
    void this.router.navigate(['/login']);
  }

  setUser(user: User): void {
    this.userState.set(user);
  }

  private clearSession(): void {
    this.profileRequest?.unsubscribe();
    this.profileRequest = null;
    this.notifications.stopPolling();
    this.storage.clear();
    this.workTimeZone.reset();
    this.userState.set(null);
  }

  private requestRefresh(): Promise<AuthResponse> {
    return firstValueFrom(
      this.http.post<AuthResponse>(`${this.baseUrl}/refresh-token`, null, WITH_COOKIES),
    );
  }

  private withRefreshLock<T>(task: () => Promise<T>): Promise<T> {
    const locks = typeof navigator === 'undefined' ? undefined : navigator.locks;
    return locks ? locks.request(REFRESH_LOCK, task) : task();
  }

  private startSession(response: AuthResponse): void {
    this.storage.saveAccessToken(response.accessToken);
    this.setUser(response.user);
    this.loadProfile();
  }

  private loadProfile(): void {
    this.profileRequest?.unsubscribe();
    this.profileLoaded = new Promise<void>((resolve) => {
      this.profileRequest = this.http
        .get<Profile>(this.profileUrl)
        .pipe(finalize(() => resolve()))
        .subscribe({
          next: (profile) => this.applyProfile(profile),
          error: () => undefined,
        });
    });
  }

  private applyProfile({ workTimeZone, ...user }: Profile): void {
    this.userState.set(user);
    this.workTimeZone.set(workTimeZone);
  }
}
