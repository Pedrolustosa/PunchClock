import { signal } from '@angular/core';
import { TestBed } from '@angular/core/testing';
import { TranslateService } from '@ngx-translate/core';
import pt from '../../public/i18n/pt.json';
import { LanguageCode, LanguageService } from '../app/core/services/language.service';

export function usePortuguese(): TranslateService {
  const translate = TestBed.inject(TranslateService);
  translate.setTranslation('pt', pt);
  translate.use('pt');
  return translate;
}

export const PORTUGUESE_LANGUAGE = {
  provide: LanguageService,
  useValue: { currentLanguage: signal<LanguageCode>('pt').asReadonly() },
};
