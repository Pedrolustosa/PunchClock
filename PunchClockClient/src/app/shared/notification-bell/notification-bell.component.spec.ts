import { provideHttpClient } from '@angular/common/http';
import { HttpTestingController, provideHttpClientTesting } from '@angular/common/http/testing';
import { ComponentFixture, TestBed } from '@angular/core/testing';
import { Router, provideRouter } from '@angular/router';
import { provideTranslateService } from '@ngx-translate/core';
import { environment } from '../../../environments/environment';
import { Notification, PagedNotifications } from '../../core/models/notification.model';
import { AuthService } from '../../core/services/auth.service';
import { NotificationService } from '../../core/services/notification.service';
import { textOf } from '../../../testing/dom';
import { PORTUGUESE_LANGUAGE, usePortuguese } from '../../../testing/i18n';
import { NotificationBellComponent } from './notification-bell.component';

const URL = `${environment.apiUrl}/api/notifications`;
const NOW = new Date('2026-12-31T12:00:00Z');
const MINUTE = 60_000;

function notification(id: string, isRead: boolean, link = '/adjustments'): Notification {
  return {
    id,
    kind: 'AdjustmentApproved',
    params: { adjustmentKind: 'Add', workDate: '2026-12-30' },
    link,
    createdAt: '2026-12-31T11:55:00Z',
    readAt: isRead ? '2026-12-31T11:56:00Z' : null,
    isRead,
  };
}

function page(items: Notification[]): PagedNotifications {
  return {
    items,
    page: 1,
    pageSize: 10,
    totalItems: items.length,
    totalPages: 1,
    unreadCount: items.filter((item) => !item.isRead).length,
  };
}

let hidden = false;

function setHidden(value: boolean): void {
  hidden = value;
  document.dispatchEvent(new Event('visibilitychange'));
}

interface Rendered {
  fixture: ComponentFixture<NotificationBellComponent>;
  http: HttpTestingController;
  service: NotificationService;
  router: Router;
}

function render(): Rendered {
  TestBed.configureTestingModule({
    imports: [NotificationBellComponent],
    providers: [
      provideHttpClient(),
      provideHttpClientTesting(),
      provideRouter([
        { path: 'adjustments', children: [] },
        { path: 'login', children: [] },
      ]),
      provideTranslateService({ fallbackLang: 'pt' }),
      PORTUGUESE_LANGUAGE,
    ],
  });
  usePortuguese();
  const fixture = TestBed.createComponent(NotificationBellComponent);
  fixture.detectChanges();
  return {
    fixture,
    http: TestBed.inject(HttpTestingController),
    service: TestBed.inject(NotificationService),
    router: TestBed.inject(Router),
  };
}

function answerCount(http: HttpTestingController, count: number): void {
  http.expectOne(`${URL}/unread-count`).flush({ count });
}

function countRequests(http: HttpTestingController): number {
  return http.match(`${URL}/unread-count`).length;
}

function badge(fixture: ComponentFixture<NotificationBellComponent>): string | null {
  fixture.detectChanges();
  return (fixture.nativeElement as HTMLElement).querySelector('.bell-badge')?.textContent?.trim() ?? null;
}

function openPanel(rendered: Rendered, items: Notification[]): void {
  const { fixture, http } = rendered;
  (fixture.nativeElement as HTMLElement).querySelector<HTMLButtonElement>('.bell-button')?.click();
  fixture.detectChanges();
  http.expectOne((request) => request.url === URL).flush(page(items));
  vi.advanceTimersByTime(0);
  fixture.detectChanges();
}

describe('NotificationBellComponent', () => {
  beforeEach(() => {
    hidden = false;
    vi.spyOn(document, 'hidden', 'get').mockImplementation(() => hidden);
    vi.useFakeTimers({ now: NOW, toFake: ['setInterval', 'clearInterval', 'setTimeout', 'clearTimeout', 'Date'] });
  });

  afterEach(() => {
    TestBed.inject(NotificationService).stopPolling();
    vi.useRealTimers();
    vi.restoreAllMocks();
  });

  it('shows the unread count from polling and refreshes it every minute', () => {
    const { fixture, http, service } = render();
    service.startPolling();

    answerCount(http, 3);
    expect(badge(fixture)).toBe('3');

    vi.advanceTimersByTime(MINUTE);
    answerCount(http, 120);
    expect(badge(fixture)).toBe('99+');

    vi.advanceTimersByTime(MINUTE);
    answerCount(http, 0);
    expect(badge(fixture)).toBeNull();
  });

  it('opens the panel with the translated notifications', () => {
    const rendered = render();

    openPanel(rendered, [notification('n1', false), notification('n2', true)]);

    const text = textOf(rendered.fixture);
    expect(text).toContain('Seu ajuste (Adicionar batida) do dia 30/12/2026 foi aprovado.');
    expect(text).toContain('há 5 minutos');
    expect(rendered.fixture.nativeElement.querySelectorAll('.unread-marker')).toHaveLength(1);
  });

  it('shows the empty state', () => {
    const rendered = render();

    openPanel(rendered, []);

    expect(textOf(rendered.fixture)).toContain('Nenhuma notificação por aqui.');
  });

  it('marks an item as read and follows its internal link', async () => {
    const rendered = render();
    openPanel(rendered, [notification('n1', false)]);

    rendered.fixture.nativeElement.querySelector('.bell-item').click();
    rendered.http.expectOne(`${URL}/n1/read`).flush(null);
    answerCount(rendered.http, 0);
    await vi.runAllTimersAsync();

    expect(rendered.router.url).toBe('/adjustments');
    expect(rendered.fixture.nativeElement.querySelector('.bell-panel')).toBeNull();
  });

  it('does not follow an external link', async () => {
    const rendered = render();
    openPanel(rendered, [notification('n1', true, 'https://evil.com')]);

    rendered.fixture.nativeElement.querySelector('.bell-item').click();
    await vi.runAllTimersAsync();

    rendered.http.expectNone(`${URL}/n1/read`);
    expect(rendered.router.url).toBe('/');
  });

  it('marks all as read', () => {
    const rendered = render();
    openPanel(rendered, [notification('n1', false), notification('n2', false)]);

    rendered.fixture.nativeElement.querySelector('.mark-all').click();
    rendered.http.expectOne(`${URL}/read-all`).flush({ updated: 2 });
    rendered.fixture.detectChanges();

    expect(rendered.fixture.nativeElement.querySelectorAll('.unread-marker')).toHaveLength(0);
    expect(badge(rendered.fixture)).toBeNull();
  });

  it('pauses polling while the tab is hidden and resumes when it is visible', () => {
    const { http, service } = render();
    service.startPolling();
    answerCount(http, 1);

    setHidden(true);
    vi.advanceTimersByTime(5 * MINUTE);
    expect(countRequests(http)).toBe(0);

    setHidden(false);
    answerCount(http, 2);
    vi.advanceTimersByTime(MINUTE);
    answerCount(http, 2);
  });

  it('stops polling on logout', () => {
    const { fixture, http, service } = render();
    service.startPolling();
    answerCount(http, 4);
    expect(badge(fixture)).toBe('4');

    TestBed.inject(AuthService).logout().subscribe();
    http.expectOne(`${environment.apiUrl}/api/auth/logout`).flush(null);
    vi.advanceTimersByTime(10 * MINUTE);
    setHidden(true);
    setHidden(false);

    expect(countRequests(http)).toBe(0);
    expect(badge(fixture)).toBeNull();
  });
});
