import { Component, computed, inject, input, output } from '@angular/core';
import { RouterLink, RouterLinkActive } from '@angular/router';
import { TranslatePipe } from '@ngx-translate/core';
import { environment } from '../../../environments/environment';
import { AuthService } from '../../core/services/auth.service';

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

  protected readonly appName = environment.appName;
  protected readonly isAdmin = computed(
    () => this.authService.currentUser()?.roles.includes('Admin') ?? false,
  );
}
