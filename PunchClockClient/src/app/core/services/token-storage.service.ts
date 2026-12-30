import { Injectable } from '@angular/core';
import { User } from '../models/user.model';

const USER_KEY = 'punchclock.user';
const LEGACY_TOKEN_KEYS = ['punchclock.accessToken', 'punchclock.refreshToken'];

@Injectable({ providedIn: 'root' })
export class TokenStorageService {
  private accessToken: string | null = null;

  constructor() {
    LEGACY_TOKEN_KEYS.forEach((key) => this.remove(key));
  }

  getAccessToken(): string | null {
    return this.accessToken;
  }

  saveAccessToken(accessToken: string): void {
    this.accessToken = accessToken;
  }

  getUser(): User | null {
    const raw = this.read(USER_KEY);
    if (!raw) {
      return null;
    }
    try {
      return JSON.parse(raw) as User;
    } catch {
      return null;
    }
  }

  saveUser(user: User): void {
    this.write(USER_KEY, JSON.stringify(user));
  }

  clear(): void {
    this.accessToken = null;
    this.remove(USER_KEY);
  }

  private read(key: string): string | null {
    try {
      return localStorage.getItem(key);
    } catch {
      return null;
    }
  }

  private write(key: string, value: string): void {
    try {
      localStorage.setItem(key, value);
    } catch {
      return;
    }
  }

  private remove(key: string): void {
    try {
      localStorage.removeItem(key);
    } catch {
      return;
    }
  }
}
