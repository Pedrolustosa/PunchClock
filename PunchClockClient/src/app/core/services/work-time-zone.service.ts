import { Injectable, signal } from '@angular/core';

export const DEFAULT_TIME_ZONE = 'UTC';

@Injectable({ providedIn: 'root' })
export class WorkTimeZoneService {
  private readonly state = signal(DEFAULT_TIME_ZONE);

  readonly timeZone = this.state.asReadonly();

  set(timeZone: string | null | undefined): void {
    if (timeZone) {
      this.state.set(timeZone);
    }
  }

  reset(): void {
    this.state.set(DEFAULT_TIME_ZONE);
  }

  resolve(override?: string | null): string {
    return override || this.state();
  }
}
