import { Component, computed, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { Schedule, WEEKDAYS } from '../../core/models/schedule.model';
import { formatMinutes } from '../../core/utils/minutes';

@Component({
  selector: 'app-schedule-summary',
  imports: [TranslatePipe],
  templateUrl: './schedule-summary.component.html',
  styleUrl: './schedule-summary.component.scss',
})
export class ScheduleSummaryComponent {
  readonly schedule = input.required<Schedule>();

  protected readonly days = computed(() =>
    WEEKDAYS.map((day) => ({ day, active: this.schedule().workDays.includes(day) })),
  );
  protected readonly dailyLoad = computed(() => formatMinutes(this.schedule().dailyMinutes));
}
