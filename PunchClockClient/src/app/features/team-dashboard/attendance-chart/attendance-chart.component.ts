import { Component, computed, inject, input } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { TrendDay } from '../../../core/models/team-dashboard.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

const WIDTH = 640;
const HEIGHT = 240;
const MARGIN = { top: 12, right: 8, bottom: 28, left: 32 };
const PLOT_WIDTH = WIDTH - MARGIN.left - MARGIN.right;
const PLOT_HEIGHT = HEIGHT - MARGIN.top - MARGIN.bottom;
const MAX_TICKS = 5;

const SERIES_COLORS = {
  present: '#047857',
  absent: '#b91c1c',
  excused: '#0369a1',
} as const;

type SeriesKey = keyof typeof SERIES_COLORS;

interface Segment {
  key: SeriesKey;
  y: number;
  height: number;
  color: string;
}

interface Bar {
  day: TrendDay;
  label: string;
  tooltip: Record<string, string | number>;
  x: number;
  width: number;
  labelX: number;
  segments: Segment[];
}

interface Tick {
  value: number;
  y: number;
}

@Component({
  selector: 'app-attendance-chart',
  imports: [TranslatePipe],
  templateUrl: './attendance-chart.component.html',
  styleUrl: './attendance-chart.component.scss',
})
export class AttendanceChartComponent {
  private readonly languageService = inject(LanguageService);

  readonly trend = input<TrendDay[]>([]);

  protected readonly width = WIDTH;
  protected readonly height = HEIGHT;
  protected readonly margin = MARGIN;
  protected readonly plotRight = WIDTH - MARGIN.right;
  protected readonly baseline = MARGIN.top + PLOT_HEIGHT;
  protected readonly series: readonly { key: SeriesKey; label: string; color: string }[] = [
    { key: 'present', label: 'teamDashboard.chart.present', color: SERIES_COLORS.present },
    { key: 'absent', label: 'teamDashboard.chart.absent', color: SERIES_COLORS.absent },
    { key: 'excused', label: 'teamDashboard.chart.excused', color: SERIES_COLORS.excused },
  ];

  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(LOCALES[this.languageService.currentLanguage()], {
        day: '2-digit',
        month: '2-digit',
        timeZone: 'UTC',
      }),
  );

  private readonly step = computed(() => {
    const max = Math.max(0, ...this.trend().map((day) => day.present + day.absent + day.excused));
    return Math.max(1, Math.ceil(max / MAX_TICKS));
  });

  private readonly maxValue = computed(() => {
    const max = Math.max(1, ...this.trend().map((day) => day.present + day.absent + day.excused));
    return Math.ceil(max / this.step()) * this.step();
  });

  protected readonly ticks = computed<Tick[]>(() => {
    const ticks: Tick[] = [];
    for (let value = 0; value <= this.maxValue(); value += this.step()) {
      ticks.push({ value, y: this.scale(value) });
    }
    return ticks;
  });

  protected readonly bars = computed<Bar[]>(() => {
    const days = this.trend();
    const band = PLOT_WIDTH / Math.max(days.length, 1);
    const barWidth = Math.min(band * 0.6, 36);
    return days.map((day, index) => {
      const x = MARGIN.left + band * index + (band - barWidth) / 2;
      const label = this.formatDate(day.date);
      let top = this.baseline;
      const segments: Segment[] = [];
      for (const key of ['present', 'absent', 'excused'] as const) {
        const height = this.baseline - this.scale(day[key]);
        if (height > 0) {
          top -= height;
          segments.push({ key, y: top, height, color: SERIES_COLORS[key] });
        }
      }
      return {
        day,
        label,
        tooltip: { date: label, present: day.present, absent: day.absent, excused: day.excused },
        x,
        width: barWidth,
        labelX: x + barWidth / 2,
        segments,
      };
    });
  });

  protected formatDate(value: string): string {
    return this.dateFormatter().format(new Date(`${value}T00:00:00Z`));
  }

  private scale(value: number): number {
    return MARGIN.top + PLOT_HEIGHT - (value / this.maxValue()) * PLOT_HEIGHT;
  }
}
