import { Component, inject, input, output } from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';
import { AuthService } from '../../core/services/auth.service';
import { LanguageSwitcherComponent } from '../../shared/language-switcher/language-switcher.component';
import { NotificationBellComponent } from '../../shared/notification-bell/notification-bell.component';

@Component({
  selector: 'app-navbar',
  imports: [TranslatePipe, LanguageSwitcherComponent, NotificationBellComponent],
  templateUrl: './navbar.component.html',
  styleUrl: './navbar.component.scss',
})
export class NavbarComponent {
  readonly sidebarOpen = input.required<boolean>();
  readonly menuToggle = output<void>();

  protected readonly authService = inject(AuthService);

  protected logout(): void {
    this.authService.logout().subscribe();
  }
}
