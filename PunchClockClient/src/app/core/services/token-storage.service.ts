import { Injectable } from '@angular/core';

const LEGACY_KEYS = ['punchclock.accessToken', 'punchclock.refreshToken', 'punchclock.user'];

@Injectable({ providedIn: 'root' })
export class TokenStorageService {
  private accessToken: string | null = null;

  constructor() {
    LEGACY_KEYS.forEach((key) => this.remove(key));
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  saveAccessToken(accessToken: string): void {
    this.accessToken = accessToken;
  }

  clear(): void {
    this.accessToken = null;
  }

  private remove(key: string): void {
    try {
      localStorage.removeItem(key);
    } catch {
      return;
    }
  }
}
