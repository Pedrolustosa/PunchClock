import { COMPANY_ROLES, hasAnyRole } from '../../../core/models/user.model';
import { Component, computed, inject } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { AuthService } from '../../../core/services/auth.service';

interface ReportTab {
  path: string;
  label: string;
}

@Component({
  selector: 'app-reports-shell',
  imports: [RouterLink, RouterLinkActive, RouterOutlet, TranslatePipe],
  templateUrl: './reports-shell.component.html',
  styleUrl: './reports-shell.component.scss',
})
export class ReportsShellComponent {
  private readonly authService = inject(AuthService);

  protected readonly subtitleKey = computed(() =>
    hasAnyRole(this.authService.currentUser(), COMPANY_ROLES)
      ? 'reports.subtitle'
      : 'reports.subtitleTeam',
  );
  protected readonly tabs: readonly ReportTab[] = [
    { path: 'monthly-summary', label: 'reports.tabs.monthlySummary' },
    { path: 'occurrences', label: 'reports.tabs.occurrences' },
    { path: 'hour-bank', label: 'reports.tabs.hourBank' },
  ];
}
