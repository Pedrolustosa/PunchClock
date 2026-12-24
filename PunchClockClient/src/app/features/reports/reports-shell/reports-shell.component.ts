import { Component } from '@angular/core';
import { RouterLink, RouterLinkActive, RouterOutlet } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';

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
  protected readonly tabs: readonly ReportTab[] = [
    { path: 'monthly-summary', label: 'reports.tabs.monthlySummary' },
    { path: 'occurrences', label: 'reports.tabs.occurrences' },
    { path: 'hour-bank', label: 'reports.tabs.hourBank' },
  ];
}
