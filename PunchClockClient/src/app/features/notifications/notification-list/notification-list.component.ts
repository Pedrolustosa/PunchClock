import { Component, computed, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { ActivatedRoute, ParamMap, Router } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subject, catchError, map, of, switchMap } from 'rxjs';
import {
  NotificationListParams,
  PagedNotifications,
} from '../../../core/models/notification.model';
import { LanguageService } from '../../../core/services/language.service';
import { NotificationService } from '../../../core/services/notification.service';
import { resolveHttpErrorMessage } from '../../../core/utils/http-error';
import { NotificationView, toNotificationView } from '../../../core/utils/notification-text';

const PAGE_SIZE = 20;

type LoadResult = { page: PagedNotifications } | { error: unknown };

function parsePage(value: string | null): number {
  const page = Number(value);
  return Number.isInteger(page) && page >= 1 ? page : 1;
}

@Component({
  selector: 'app-notification-list',
  imports: [TranslatePipe],
  templateUrl: './notification-list.component.html',
  styleUrl: './notification-list.component.scss',
})
export class NotificationListComponent {
  private readonly notificationService = inject(NotificationService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly route = inject(ActivatedRoute);
  private readonly requests = new Subject<NotificationListParams>();

  protected readonly params = signal<NotificationListParams>({
    unreadOnly: false,
    page: 1,
    pageSize: PAGE_SIZE,
  });
  protected readonly result = signal<PagedNotifications | null>(null);
  protected readonly loading = signal(true);
  protected readonly loadError = signal<string | null>(null);
  protected readonly markingAll = signal(false);
  private readonly now = signal(new Date());

  protected readonly totalPages = computed(() => Math.max(this.result()?.totalPages ?? 0, 1));
  protected readonly views = computed<NotificationView[]>(() => {
    const language = this.languageService.currentLanguage();
    const now = this.now();
    return (this.result()?.items ?? []).map((item) =>
      toNotificationView(item, this.translate, language, now),
    );
  });
  protected readonly hasUnread = computed(() => (this.result()?.unreadCount ?? 0) > 0);

  constructor() {
    this.requests
      .pipe(
        switchMap((params) =>
          this.notificationService.list(params).pipe(
            map((page): LoadResult => ({ page })),
            catchError((error: unknown) => of<LoadResult>({ error })),
          ),
        ),
        takeUntilDestroyed(),
      )
      .subscribe((result) => this.applyResult(result));

    this.route.queryParamMap
      .pipe(takeUntilDestroyed())
      .subscribe((query) => this.applyQuery(query));
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(null);
    this.requests.next(this.params());
  }

  protected onUnreadOnlyChange(event: Event): void {
    this.navigate({ unreadOnly: (event.target as HTMLInputElement).checked, page: 1 });
  }

  protected goToPage(page: number): void {
    if (page >= 1 && page <= this.totalPages()) {
      this.navigate({ page });
    }
  }

  protected openItem(view: NotificationView): void {
    if (!view.isRead) {
      this.notificationService.markRead(view.id).subscribe({ error: () => undefined });
    }
    if (view.link) {
      void this.router.navigateByUrl(view.link);
      return;
    }
    if (!view.isRead) {
      this.result.update((page) =>
        page
          ? {
              ...page,
              unreadCount: Math.max(page.unreadCount - 1, 0),
              items: page.items.map((item) =>
                item.id === view.id ? { ...item, isRead: true } : item,
              ),
            }
          : page,
      );
    }
  }

  protected markAllRead(): void {
    this.markingAll.set(true);
    this.notificationService.markAllRead().subscribe({
      next: () => {
        this.markingAll.set(false);
        this.load();
      },
      error: (error: unknown) => {
        this.markingAll.set(false);
        this.loadError.set(resolveHttpErrorMessage(error, this.translate));
      },
    });
  }

  private applyQuery(query: ParamMap): void {
    this.params.set({
      unreadOnly: query.get('unreadOnly') === 'true',
      page: parsePage(query.get('page')),
      pageSize: PAGE_SIZE,
    });
    this.load();
  }

  private applyResult(result: LoadResult): void {
    this.loading.set(false);
    if ('error' in result) {
      this.loadError.set(resolveHttpErrorMessage(result.error, this.translate));
      return;
    }
    this.now.set(new Date());
    this.result.set(result.page);
  }

  private navigate(changes: Partial<NotificationListParams>): void {
    const next = { ...this.params(), ...changes };
    void this.router.navigate([], {
      relativeTo: this.route,
      queryParams: {
        unreadOnly: next.unreadOnly ? 'true' : null,
        page: next.page === 1 ? null : next.page,
      },
      replaceUrl: true,
    });
  }
}
