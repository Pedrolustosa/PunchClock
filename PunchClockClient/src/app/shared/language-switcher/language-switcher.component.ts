import { Component, inject } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { LanguageCode, LanguageService } from '../../core/services/language.service';

@Component({
  selector: 'app-language-switcher',
  imports: [TranslatePipe],
  templateUrl: './language-switcher.component.html',
  styleUrl: './language-switcher.component.scss',
})
export class LanguageSwitcherComponent {
  protected readonly languageService = inject(LanguageService);

  protected onChange(event: Event): void {
    const code = (event.target as HTMLSelectElement).value as LanguageCode;
    void this.languageService.use(code);
  }
}
