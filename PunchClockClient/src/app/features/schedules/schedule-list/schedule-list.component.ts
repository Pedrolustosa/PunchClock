import { Component, OnInit, inject, signal } from '@angular/core';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { EmployeeSchedule } from '../../../core/models/schedule.model';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { ScheduleSummaryComponent } from '../../../shared/schedule-summary/schedule-summary.component';
import { ScheduleService } from '../schedule.service';

@Component({
  selector: 'app-schedule-list',
  imports: [RouterLink, TranslatePipe, ScheduleSummaryComponent],
  templateUrl: './schedule-list.component.html',
  styleUrl: './schedule-list.component.scss',
})
export class ScheduleListComponent implements OnInit {
  private readonly scheduleService = inject(ScheduleService);
  private readonly translate = inject(TranslateService);

  protected readonly items = signal<EmployeeSchedule[]>([]);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);

  ngOnInit(): void {
    this.loadSchedules();
  }

  protected loadSchedules(): void {
    this.loading.set(true);
    this.loadError.set(null);

    this.scheduleService.loadAll().subscribe({
      next: (items) => {
        this.items.set(items);
        this.loading.set(false);
      },
      error: (error: unknown) => {
        this.loading.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }
}
