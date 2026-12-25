import { Component, computed, input, output } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { TeamSummary } from '../../../core/models/team-dashboard.model';
import { formatSignedDuration } from '../../../core/utils/duration';
import { formatMinutes } from '../../../core/utils/minutes';
import { balanceClass, shiftDays } from '../../reports/report-query';

interface CountItem {
  label: string;
  value: number;
}

@Component({
  selector: 'app-team-kpis',
  imports: [RouterLink, TranslatePipe],
  templateUrl: './team-kpis.component.html',
  styleUrl: './team-kpis.component.scss',
})
export class TeamKpisComponent {
  readonly summary = input<TeamSummary | null>(null);
  readonly loading = input(false);
  readonly error = input<string | null>(null);
  readonly noTeam = input(false);
  readonly referenceDate = input.required<string>();
  readonly department = input<string | null>(null);
  readonly retry = output<void>();

  protected readonly expected = computed(() =>
    formatMinutes((this.summary()?.monthToDate.expectedSeconds ?? 0) / 60),
  );
  protected readonly worked = computed(() =>
    formatMinutes((this.summary()?.monthToDate.workedSeconds ?? 0) / 60),
  );
  protected readonly balance = computed(() =>
    formatSignedDuration(this.summary()?.monthToDate.balanceSeconds ?? 0),
  );
  protected readonly balanceClass = computed(() =>
    balanceClass(this.summary()?.monthToDate.balanceSeconds ?? 0),
  );

  protected readonly counts = computed<CountItem[]>(() => {
    const occurrences = this.summary()?.monthToDate.occurrences;
    if (!occurrences) {
      return [];
    }
    return [
      { label: 'teamDashboard.summary.absences', value: occurrences.unjustifiedAbsence },
      { label: 'teamDashboard.summary.late', value: occurrences.late },
      { label: 'teamDashboard.summary.earlyLeave', value: occurrences.earlyLeave },
      { label: 'teamDashboard.summary.incomplete', value: occurrences.incompleteDay },
    ];
  });

  protected readonly incompleteQuery = computed(() => ({
    types: 'IncompleteDay',
    dateFrom: shiftDays(this.referenceDate(), -7),
    dateTo: shiftDays(this.referenceDate(), -1),
    department: this.department(),
  }));
}
