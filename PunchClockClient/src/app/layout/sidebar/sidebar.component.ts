import { COMPANY_ROLES, LEADER_ROLES, REVIEWER_ROLES, hasAnyRole } from '../../core/models/user.model';
import { Component, computed, effect, inject, input, output, untracked } from '@angular/core';
import { toSignal } from '@angular/core/rxjs-interop';
import { NavigationEnd, Router, RouterLink, RouterLinkActive } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { filter, map, startWith } from 'rxjs';
import { environment } from '../../../environments/environment';
import { AuthService } from '../../core/services/auth.service';
import { AdjustmentService } from '../../features/adjustments/adjustment.service';

const REVIEW_PATH = '/adjustments/review';

@Component({
  selector: 'app-sidebar',
  imports: [RouterLink, RouterLinkActive, TranslatePipe],
  templateUrl: './sidebar.component.html',
  styleUrl: './sidebar.component.scss',
})
export class SidebarComponent {
  readonly open = input.required<boolean>();
  readonly closed = output<void>();

  private readonly authService = inject(AuthService);
  private readonly adjustmentService = inject(AdjustmentService);
  private readonly router = inject(Router);

  private readonly url = toSignal(
    this.router.events.pipe(
      filter((event) => event instanceof NavigationEnd),
      map(() => this.router.url),
      startWith(this.router.url),
    ),
    { initialValue: this.router.url },
  );

  protected readonly appName = environment.appName;
  protected readonly isAdmin = computed(
    () => this.authService.currentUser()?.roles.includes('Admin') ?? false,
  );
  protected readonly isHrStaff = computed(() =>
    hasAnyRole(this.authService.currentUser(), COMPANY_ROLES),
  );
  protected readonly canReview = computed(() =>
    hasAnyRole(this.authService.currentUser(), REVIEWER_ROLES),
  );
  protected readonly isTeamManager = computed(
    () => hasAnyRole(this.authService.currentUser(), LEADER_ROLES) && !this.isHrStaff(),
  );
  protected readonly pendingCount = this.adjustmentService.pendingCount;
  protected readonly ownAdjustmentsActive = computed(() => {
    const path = this.url().split(/[?#]/)[0];
    return (
      (path === '/adjustments' || path.startsWith('/adjustments/')) &&
      path !== REVIEW_PATH &&
      !path.startsWith(`${REVIEW_PATH}/`)
    );
  });

  constructor() {
    effect(() => {
      if (this.canReview()) {
        untracked(() => this.adjustmentService.refreshPendingCount());
      }
    });
  }
}
