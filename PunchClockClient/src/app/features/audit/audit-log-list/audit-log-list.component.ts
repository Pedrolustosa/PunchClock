import { NgTemplateOutlet } from '@angular/common';
import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { FormControl, ReactiveFormsModule } from '@angular/forms';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, debounceTime, distinctUntilChanged, map, of, switchMap } from 'rxjs';
import {
  AuditActionInfo,
  AuditLog,
  AuditLogListParams,
  PagedAuditLogs,
} from '../../../core/models/audit.model';
import { LanguageCode, LanguageService } from '../../../core/services/language.service';
import { WorkTimeZoneService } from '../../../core/services/work-time-zone.service';
import { formatDateTime } from '../../../core/utils/time-format';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { AuditService } from '../audit.service';

const PAGE_SIZE = 20;

const DATE_PATTERN = /^\d{4}-\d{2}-\d{2}$/;
const DATE_TIME_PATTERN = /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}/;
const MONTH_PATTERN = /^\d{4}-\d{2}$/;
const TIME_PATTERN = /^(\d{2}:\d{2})(:\d{2}(\.\d+)?)?$/;
const ENTITY_PATTERN = /^[A-Za-z]+$/;
const ACTION_PATTERN = /^[A-Za-z]+\.[A-Za-z]+$/;

const SYSTEM_ACTOR = 'System';
const INCONSISTENCY_ENTITY = 'Inconsistency';
const GEOLOCATION_ENTITY = 'Geolocation';
const AUTH_ENTITY = 'Auth';
const EMPTY_VALUE = '—';

const NESTED_KEYS = new Set(['changes', 'before', 'after', 'dayBefore', 'dayAfter']);

const HAS_NOTE_KEY = 'hasNote';
const NOTE_LENGTH_KEY = 'noteLength';

const KIND_KEYS: Record<string, string> = {
  Adjustment: 'adjustments.kind',
  Absence: 'absences.kind',
  Holiday: 'holidays.kind',
  HourBankEntry: 'hourBank.kind',
};

const LOCALES: Record<LanguageCode, string> = {
  pt: 'pt-BR',
  en: 'en-US',
};

type LoadResult = { page: PagedAuditLogs } | { error: unknown };

interface DetailRow {
  key: string;
  label: string;
  value: string | null;
  lines: string[];
}

function parseDate(value: string | null): string | null {
  return value && DATE_PATTERN.test(value) ? value : null;
}

function parsePattern(value: string | null, pattern: RegExp): string | null {
  return value && pattern.test(value) ? value : null;
}

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value);
}

function toQueryParams(params: AuditLogListParams): Record<string, string | number | null> {
  return {
    dateFrom: params.dateFrom,
    dateTo: params.dateTo,
    entityType: params.entityType,
    action: params.action,
    search: params.search || null,
    page: params.page === 1 ? null : params.page,
  };
}

@Component({
  selector: 'app-audit-log-list',
  imports: [NgTemplateOutlet, ReactiveFormsModule, TranslatePipe],
  templateUrl: './audit-log-list.component.html',
  styleUrl: './audit-log-list.component.scss',
})
export class AuditLogListComponent {
  private readonly auditService = inject(AuditService);
  private readonly languageService = inject(LanguageService);
  private readonly workTimeZone = inject(WorkTimeZoneService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<AuditLogListParams>();

  protected readonly searchControl = new FormControl('', { nonNullable: true });
  protected readonly params = signal<AuditLogListParams>({
    dateFrom: null,
    dateTo: null,
    entityType: null,
    action: null,
    search: '',
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly actions = signal<AuditActionInfo[]>([]);
  protected readonly result = signal<PagedAuditLogs | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly expanded = signal<ReadonlySet<string>>(new Set());

  protected readonly entities = computed(() => [
    ...new Set(this.actions().map((item) => item.entityType)),
  ]);
  protected readonly visibleActions = computed(() => {
    const entityType = this.params().entityType;
    return this.actions().filter((item) => !entityType || item.entityType === entityType);
  });
  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly hasFilters = computed(() => {
    const params = this.params();
    return Boolean(
      params.dateFrom || params.dateTo || params.entityType || params.action || params.search,
    );
  });

  private readonly locale = computed(() => LOCALES[this.languageService.currentLanguage()]);
  private readonly dateFormatter = computed(
    () =>
      new Intl.DateTimeFormat(this.locale(), {
        day: '2-digit',
        month: '2-digit',
        year: 'numeric',
        timeZone: 'UTC',
      }),
  );
  private readonly monthFormatter = computed(
    () => new Intl.DateTimeFormat(this.locale(), { month: 'long', year: 'numeric', timeZone: 'UTC' }),
  );

  constructor() {
    this.requests
      .pipe(
        switchMap((params) =>
          this.auditService.list(params).pipe(
            map((page): LoadResult => ({ page })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.auditService
      .actions()
      .pipe(takeUntilDestroyed())
      .subscribe({
        next: (actions) => this.actions.set(actions),
        error: () => this.actions.set([]),
      });

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));

    this.searchControl.valueChanges
      .pipe(debounceTime(300), distinctUntilChanged(), takeUntilDestroyed())
      .subscribe((search) => {
        if (search.trim() !== this.params().search) {
          this.navigate({ search: search.trim(), page: 1 });
        }
      });
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected onFromChange(event: Event): void {
    const dateFrom = parseDate((event.target as HTMLInputElement).value);
    const dateTo = this.params().dateTo;
    this.navigate({
      dateFrom,
      dateTo: dateFrom && dateTo && dateTo < dateFrom ? null : dateTo,
      page: 1,
    });
  }

  protected onToChange(event: Event): void {
    this.navigate({ dateTo: parseDate((event.target as HTMLInputElement).value), page: 1 });
  }

  protected onEntityChange(event: Event): void {
    const entityType = parsePattern((event.target as HTMLSelectElement).value, ENTITY_PATTERN);
    const action = this.params().action;
    const keepAction =
      action !== null && (entityType === null || action.startsWith(`${entityType}.`));
    this.navigate({ entityType, action: keepAction ? action : null, page: 1 });
  }

  protected onActionChange(event: Event): void {
    this.navigate({
      action: parsePattern((event.target as HTMLSelectElement).value, ACTION_PATTERN),
      page: 1,
    });
  }

  protected clearFilters(): void {
    this.searchControl.setValue('', { emitEvent: false });
    this.navigate({
      dateFrom: null,
      dateTo: null,
      entityType: null,
      action: null,
      search: '',
      page: 1,
    });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected isExpanded(log: AuditLog): boolean {
    return this.expanded().has(log.id);
  }

  protected toggle(log: AuditLog): void {
    const next = new Set(this.expanded());
    if (next.has(log.id)) {
      next.delete(log.id);
    } else {
      next.add(log.id);
    }
    this.expanded.set(next);
  }

  protected occurredAt(log: AuditLog): string {
    return formatDateTime(log.occurredAt, this.locale(), this.workTimeZone.timeZone());
  }

  protected actionLabel(action: string): string {
    return this.optional(`audit.action.${action}`) ?? action;
  }

  protected entityLabel(entityType: string): string {
    return this.optional(`audit.entity.${entityType}`) ?? entityType;
  }

  protected actorName(log: AuditLog): string {
    return log.actorId === null && log.actorName === SYSTEM_ACTOR
      ? (this.translate.instant('audit.system') as string)
      : log.actorName;
  }

  protected detailRows(log: AuditLog): DetailRow[] {
    const details = log.details ?? {};
    const entries = Object.entries(details).filter(
      ([key]) => key !== NOTE_LENGTH_KEY || !(HAS_NOTE_KEY in details),
    );
    return entries.map(([key, value]) => {
      if (key === HAS_NOTE_KEY) {
        return this.noteRow(value, details[NOTE_LENGTH_KEY]);
      }
      const label = this.fieldLabel(key);
      if (NESTED_KEYS.has(key)) {
        return { key, label, value: null, lines: this.nestedLines(log, key, value) };
      }
      if (Array.isArray(value)) {
        return {
          key,
          label,
          value: value.length === 0 ? EMPTY_VALUE : null,
          lines: value.map((item) => this.formatValue(log, key, item)),
        };
      }
      if (isRecord(value)) {
        return { key, label, value: null, lines: this.recordLines(log, value) };
      }
      return { key, label, value: this.formatValue(log, key, value), lines: [] };
    });
  }

  private noteRow(hasNote: unknown, length: unknown): DetailRow {
    const label = this.translate.instant('audit.payload.hasNote') as string;
    if (hasNote !== true) {
      const value = this.translate.instant('audit.payload.no') as string;
      return { key: HAS_NOTE_KEY, label, value, lines: [] };
    }
    const count = typeof length === 'number' ? length : 0;
    const yes = this.translate.instant('audit.payload.yes') as string;
    const size = this.translate.instant('audit.payload.noteLength', { count }) as string;
    return { key: HAS_NOTE_KEY, label, value: `${yes}, ${size}`, lines: [] };
  }

  private nestedLines(log: AuditLog, key: string, value: unknown): string[] {
    if (key === 'changes' && isRecord(value)) {
      return Object.entries(value).map(([field, change]) => {
        const [before, after] = Array.isArray(change) ? change : [undefined, change];
        return `${this.fieldLabel(field)}: ${this.formatValue(log, field, before)} → ${this.formatValue(log, field, after)}`;
      });
    }
    if (Array.isArray(value)) {
      if (value.length === 0) {
        return [EMPTY_VALUE];
      }
      return value.map((item) =>
        isRecord(item) && 'type' in item && 'punchedAt' in item
          ? `${this.formatValue(log, 'punchType', item['type'])} — ${this.formatValue(log, 'punchedAt', item['punchedAt'])}`
          : this.formatValue(log, key, item),
      );
    }
    if (isRecord(value)) {
      return this.recordLines(log, value);
    }
    return [this.formatValue(log, key, value)];
  }

  private recordLines(log: AuditLog, value: Record<string, unknown>): string[] {
    return Object.entries(value).map(
      ([field, item]) => `${this.fieldLabel(field)}: ${this.formatValue(log, field, item)}`,
    );
  }

  private fieldLabel(key: string): string {
    return this.optional(`audit.field.${key}`) ?? this.optional(`schedule.form.${key}`) ?? key;
  }

  private formatValue(log: AuditLog, key: string, value: unknown): string {
    if (value === null || value === undefined || value === '') {
      return EMPTY_VALUE;
    }
    if (Array.isArray(value)) {
      return value.length === 0
        ? EMPTY_VALUE
        : value.map((item) => this.formatValue(log, key, item)).join(', ');
    }
    if (isRecord(value)) {
      return this.recordLines(log, value).join('; ');
    }
    if (typeof value !== 'string') {
      return String(value);
    }
    const translated = this.translatedValue(log, key, value);
    if (translated) {
      return translated;
    }
    if (DATE_PATTERN.test(value)) {
      return this.dateFormatter().format(new Date(value));
    }
    if (DATE_TIME_PATTERN.test(value)) {
      return Number.isNaN(Date.parse(value))
        ? value
        : formatDateTime(value, this.locale(), this.workTimeZone.timeZone());
    }
    if (key === 'month' && MONTH_PATTERN.test(value)) {
      return this.monthFormatter().format(new Date(`${value}-01`));
    }
    const time = TIME_PATTERN.exec(value);
    if (time) {
      return time[1];
    }
    return value;
  }

  private translatedValue(log: AuditLog, key: string, value: string): string | null {
    switch (key) {
      case 'kind':
        return KIND_KEYS[log.entityType]
          ? this.optional(`${KIND_KEYS[log.entityType]}.${value}`)
          : null;
      case 'type':
      case 'punchType':
        return this.optional(`punch.types.${value}`);
      case 'role':
      case 'roles':
        return this.optional(`roles.${value}`);
      case 'workDays':
        return this.optional(`schedule.days.${value}`);
      case 'reason':
        return log.entityType === AUTH_ENTITY ? this.optional(`audit.reason.${value}`) : null;
      case 'changedFields':
        return this.optional(`audit.field.${value}`);
      case 'registrationStatus':
        return this.optional(`employees.registration.status.${value}`);
      case 'mode':
      case 'previousMode':
        return log.entityType === GEOLOCATION_ENTITY
          ? this.optional(`geolocation.mode.${value}`)
          : null;
      case 'code':
      case 'severity':
      case 'outcome':
        return log.entityType === INCONSISTENCY_ENTITY
          ? this.optional(`inconsistencies.${key}.${value}`)
          : null;
      default:
        return null;
    }
  }

  private optional(key: string): string | null {
    const text = this.translate.instant(key) as unknown;
    return typeof text === 'string' && text !== key ? text : null;
  }

  private applyQuery(query: ParamMap): void {
    const params: AuditLogListParams = {
      dateFrom: parseDate(query.get('dateFrom')),
      dateTo: parseDate(query.get('dateTo')),
      entityType: parsePattern(query.get('entityType'), ENTITY_PATTERN),
      action: parsePattern(query.get('action'), ACTION_PATTERN),
      search: (query.get('search') ?? '').trim(),
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
    };
    if (params.dateFrom && params.dateTo && params.dateFrom > params.dateTo) {
      params.dateTo = null;
    }
    this.params.set(params);
    this.expanded.set(new Set());
    if (this.searchControl.value.trim() !== params.search) {
      this.searchControl.setValue(params.search, { emitEvent: false });
    }
    this.load();
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.result.set(result.page);
  }

  private navigate(changes: Partial<AuditLogListParams>): void {
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: toQueryParams({ ...this.params(), ...changes }),
      replaceUrl: true,
    });
  }
}
