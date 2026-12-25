import { Component, ElementRef, computed, inject, signal, viewChild } from '@angular/core';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { Subscription } from 'rxjs';
import { Notification } from '../../core/models/notification.model';
import { LanguageService } from '../../core/services/language.service';
import { NotificationService } from '../../core/services/notification.service';
import { NotificationView, toNotificationView } from '../../core/utils/notification-text';

const PANEL_SIZE = 10;
const MAX_BADGE = 99;

let nextBellId = 0;

@Component({
  selector: 'app-notification-bell',
  imports: [RouterLink, TranslatePipe],
  templateUrl: './notification-bell.component.html',
  styleUrl: './notification-bell.component.scss',
  host: {
    '(document:keydown.escape)': 'closeAndFocus()',
    '(document:click)': 'onDocumentClick($event)',
  },
})
export class NotificationBellComponent {
  private readonly notificationService = inject(NotificationService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly router = inject(Router);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  private readonly trigger = viewChild.required<ElementRef<HTMLButtonElement>>('trigger');
  private readonly panel = viewChild<ElementRef<HTMLElement>>('panel');
  private loadRequest: Subscription | null = null;

  protected readonly panelId = `notification-panel-${nextBellId++}`;
  protected readonly open = signal(false);
  protected readonly loading = signal(false);
  protected readonly loadError = signal(false);
  protected readonly markingAll = signal(false);
  protected readonly notifications = signal<Notification[]>([]);
  private readonly now = signal(new Date());

  protected readonly count = this.notificationService.unreadCount;
  protected readonly badge = computed(() => {
    const count = this.count();
    return count > MAX_BADGE ? `${MAX_BADGE}+` : String(count);
  });
  protected readonly views = computed<NotificationView[]>(() => {
    const language = this.languageService.currentLanguage();
    const now = this.now();
    return this.notifications().map((item) =>
      toNotificationView(item, this.translate, language, now),
    );
  });
  protected readonly hasUnread = computed(() => this.notifications().some((item) => !item.isRead));

  protected toggle(): void {
    if (this.open()) {
      this.close();
      return;
    }
    this.open.set(true);
    this.load();
    setTimeout(() => this.panel()?.nativeElement.focus());
  }

  protected load(): void {
    this.loading.set(true);
    this.loadError.set(false);
    this.loadRequest?.unsubscribe();
    this.loadRequest = this.notificationService
      .list({ unreadOnly: false, page: 1, pageSize: PANEL_SIZE })
      .subscribe({
        next: (page) => {
          this.now.set(new Date());
          this.notifications.set(page.items);
          this.loading.set(false);
        },
        error: () => {
          this.loading.set(false);
          this.loadError.set(true);
        },
      });
  }

  protected closeAndFocus(): void {
    if (this.open()) {
      this.close();
      this.trigger().nativeElement.focus();
    }
  }

  protected onDocumentClick(event: MouseEvent): void {
    if (this.open() && !this.host.nativeElement.contains(event.target as Node)) {
      this.close();
    }
  }

  protected openItem(view: NotificationView): void {
    if (!view.isRead) {
      this.notifications.update((items) =>
        items.map((item) => (item.id === view.id ? { ...item, isRead: true } : item)),
      );
      this.notificationService.markRead(view.id).subscribe({ error: () => undefined });
    }
    this.close();
    if (view.link) {
      void this.router.navigateByUrl(view.link);
    }
  }

  protected markAllRead(): void {
    this.markingAll.set(true);
    this.notificationService.markAllRead().subscribe({
      next: () => {
        this.markingAll.set(false);
        this.notifications.update((items) => items.map((item) => ({ ...item, isRead: true })));
      },
      error: () => this.markingAll.set(false),
    });
  }

  protected close(): void {
    this.open.set(false);
    this.loadRequest?.unsubscribe();
    this.loadRequest = null;
  }
}
