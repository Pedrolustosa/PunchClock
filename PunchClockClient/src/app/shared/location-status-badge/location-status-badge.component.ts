import { Component, computed, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { LocationStatus } from '../../core/models/geolocation.model';

const BADGES: Record<LocationStatus, string> = {
  Inside: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  Outside: 'bg-red-50 text-red-700 ring-red-300',
  LowAccuracy: 'bg-amber-50 text-amber-800 ring-amber-300',
  NotCollected: 'bg-slate-100 text-slate-600 ring-slate-300',
};

const DOTS: Record<LocationStatus, string> = {
  Inside: 'bg-emerald-500',
  Outside: 'bg-red-500',
  LowAccuracy: 'bg-amber-500',
  NotCollected: 'bg-slate-400',
};

@Component({
  selector: 'app-location-status-badge',
  imports: [TranslatePipe],
  templateUrl: './location-status-badge.component.html',
  styleUrl: './location-status-badge.component.scss',
})
export class LocationStatusBadgeComponent {
  readonly status = input.required<LocationStatus>();
  readonly siteName = input<string | null>(null);

  protected readonly badgeClass = computed(() => BADGES[this.status()]);
  protected readonly dotClass = computed(() => DOTS[this.status()]);
}
