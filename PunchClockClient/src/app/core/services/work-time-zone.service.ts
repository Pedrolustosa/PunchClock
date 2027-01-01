import { HttpClient } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Subscription } from 'rxjs';
import { environment } from '../../../environments/environment';
import { Profile } from '../models/profile.model';

export const DEFAULT_TIME_ZONE = 'UTC';

@Injectable({ providedIn: 'root' })
export class WorkTimeZoneService {
  private readonly http = inject(HttpClient);
  private readonly url = `${environment.apiUrl}/api/users/me`;
  private readonly state = signal(DEFAULT_TIME_ZONE);
  private request: Subscription | null = null;

  readonly timeZone = this.state.asReadonly();

  load(): void {
    this.request?.unsubscribe();
    this.request = this.http.get<Profile>(this.url).subscribe({
      next: (profile) => this.set(profile.workTimeZone),
      error: () => undefined,
    });
  }

  set(timeZone: string | null | undefined): void {
    if (timeZone) {
      this.state.set(timeZone);
    }
  }

  reset(): void {
    this.request?.unsubscribe();
    this.request = null;
    this.state.set(DEFAULT_TIME_ZONE);
  }

  resolve(override?: string | null): string {
    return override || this.state();
  }
}
