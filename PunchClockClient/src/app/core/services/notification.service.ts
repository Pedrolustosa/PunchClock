import { DOCUMENT } from '@angular/common';
import { HttpClient, HttpParams } from '@angular/common/http';
import { Injectable, inject, signal } from '@angular/core';
import { Observable, Subscription, tap } from 'rxjs';
import { environment } from '../../../environments/environment';
import {
  NotificationListParams,
  PagedNotifications,
  ReadAllResult,
  UnreadCount,
} from '../models/notification.model';

const POLLING_INTERVAL_MS = 60_000;

@Injectable({ providedIn: 'root' })
export class NotificationService {
  private readonly http = inject(HttpClient);
  private readonly document = inject(DOCUMENT);
  private readonly url = `${environment.apiUrl}/api/notifications`;
  private readonly countState = signal(0);
  private readonly visibilityListener = () => this.onVisibilityChange();
  private timer: ReturnType<typeof setInterval> | null = null;
  private countRequest: Subscription | null = null;
  private polling = false;

  readonly unreadCount = this.countState.asReadonly();

  list(params: NotificationListParams): Observable<PagedNotifications> {
    const query = new HttpParams()
      .set('unreadOnly', params.unreadOnly)
      .set('page', params.page)
      .set('pageSize', params.pageSize);
    return this.http
      .get<PagedNotifications>(this.url, { params: query })
      .pipe(tap((page) => this.countState.set(page.unreadCount)));
  }

  refreshUnreadCount(): void {
    this.countRequest?.unsubscribe();
    this.countRequest = this.http.get<UnreadCount>(`${this.url}/unread-count`).subscribe({
      next: (result) => this.countState.set(result.count),
      error: () => undefined,
    });
  }

  markRead(id: string): Observable<void> {
    return this.http
      .post<void>(`${this.url}/${encodeURIComponent(id)}/read`, null)
      .pipe(tap(() => this.refreshUnreadCount()));
  }

  markAllRead(): Observable<ReadAllResult> {
    return this.http
      .post<ReadAllResult>(`${this.url}/read-all`, null)
      .pipe(tap(() => this.countState.set(0)));
  }

  startPolling(): void {
    if (this.polling) {
      return;
    }
    this.polling = true;
    this.document.addEventListener('visibilitychange', this.visibilityListener);
    if (!this.document.hidden) {
      this.resume();
    }
  }

  stopPolling(): void {
    this.polling = false;
    this.document.removeEventListener('visibilitychange', this.visibilityListener);
    this.clearTimer();
    this.countRequest?.unsubscribe();
    this.countRequest = null;
    this.countState.set(0);
  }

  private onVisibilityChange(): void {
    if (!this.polling) {
      return;
    }
    if (this.document.hidden) {
      this.clearTimer();
      this.countRequest?.unsubscribe();
      return;
    }
    this.resume();
  }

  private resume(): void {
    this.clearTimer();
    this.refreshUnreadCount();
    this.timer = setInterval(() => this.refreshUnreadCount(), POLLING_INTERVAL_MS);
  }

  private clearTimer(): void {
    if (this.timer !== null) {
      clearInterval(this.timer);
      this.timer = null;
    }
  }
}
