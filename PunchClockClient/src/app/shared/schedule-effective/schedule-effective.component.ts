import { Component, computed, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { Schedule } from '../../core/models/schedule.model';
import { LanguageService } from '../../core/services/language.service';
import { LOCALES, formatIsoDate } from '../../core/utils/iso-date';

@Component({
  selector: 'app-schedule-effective',
  imports: [TranslatePipe],
  templateUrl: './schedule-effective.component.html',
  styleUrl: './schedule-effective.component.scss',
})
export class ScheduleEffectiveComponent {
  private readonly languageService = inject(LanguageService);
  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);

  readonly schedule = input.required<Schedule>();

  protected readonly since = computed(() => {
    const schedule = this.schedule();
    return schedule.isDefault || !schedule.effectiveFrom
      ? null
      : formatIsoDate(schedule.effectiveFrom, this.locale());
  });

  protected readonly upcoming = computed(() => {
    const upcoming = this.schedule().upcoming;
    return upcoming
      ? {
          date: formatIsoDate(upcoming.effectiveFrom, this.locale()),
          start: upcoming.startTime,
          end: upcoming.endTime,
        }
      : null;
  });
}
