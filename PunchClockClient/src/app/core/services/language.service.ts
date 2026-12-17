import { DOCUMENT } from '@angular/common';
import { Injectable, inject, signal } from '@angular/core';
import { TranslateService } from '@ngx-translate/core';
import { firstValueFrom } from 'rxjs';

export type LanguageCode = 'pt' | 'en';

export interface LanguageOption {
  code: LanguageCode;
  labelKey: string;
}

export const SUPPORTED_LANGUAGES: readonly LanguageOption[] = [
  { code: 'pt', labelKey: 'language.pt' },
  { code: 'en', labelKey: 'language.en' },
];

const STORAGE_KEY = 'punchclock.language';
const FALLBACK_LANGUAGE: LanguageCode = 'en';

@Injectable({ providedIn: 'root' })
export class LanguageService {
  private readonly translate = inject(TranslateService);
  private readonly document = inject(DOCUMENT);
  private readonly state = signal<LanguageCode>(FALLBACK_LANGUAGE);

  readonly currentLanguage = this.state.asReadonly();
  readonly languages = SUPPORTED_LANGUAGES;

  async init(): Promise<void> {
    await this.apply(this.resolveInitialLanguage());
  }

  async use(code: LanguageCode): Promise<void> {
    await this.apply(code);
    this.persist(code);
  }

  private async apply(code: LanguageCode): Promise<void> {
    await firstValueFrom(this.translate.use(code));
    this.state.set(code);
    this.document.documentElement.lang = code;
  }

  private resolveInitialLanguage(): LanguageCode {
    const saved = this.readSaved();
    if (saved) {
      return saved;
    }
    const browserLanguage = this.document.defaultView?.navigator.language ?? '';
    return browserLanguage.toLowerCase().startsWith('pt') ? 'pt' : 'en';
  }

  private readSaved(): LanguageCode | null {
    try {
      const value = localStorage.getItem(STORAGE_KEY);
      return SUPPORTED_LANGUAGES.some((language) => language.code === value)
        ? (value as LanguageCode)
        : null;
    } catch {
      return null;
    }
  }

  private persist(code: LanguageCode): void {
    try {
      localStorage.setItem(STORAGE_KEY, code);
    } catch {
      return;
    }
  }
}
