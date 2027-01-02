import { HttpErrorResponse } from '@angular/common/http';
import { Component, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { Router, RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { ProblemDetails } from '../../../core/models/auth.model';
import { AuthService } from '../../../core/services/auth.service';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage, translatedErrorMessage } from '../../../core/utils/http-error';
import { LanguageSwitcherComponent } from '../../../shared/language-switcher/language-switcher.component';

@Component({
  selector: 'app-login',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, LanguageSwitcherComponent],
  templateUrl: './login.component.html',
  styleUrl: './login.component.scss',
})
export class LoginComponent {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly authService = inject(AuthService);
  private readonly router = inject(Router);
  private readonly translate = inject(TranslateService);

  protected readonly appName = environment.appName;
  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly registrationEnabled = signal(false);

  protected readonly form = this.formBuilder.group({
    email: ['', [Validators.required, Validators.email]],
    password: ['', [Validators.required]],
  });

  constructor() {
    this.authService
      .registrationEnabled()
      .pipe(takeUntilDestroyed())
      .subscribe((enabled) => this.registrationEnabled.set(enabled));
  }

  protected errorOf(name: 'email' | 'password'): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    this.submitting.set(true);
    this.errorMessage.set(null);

    this.authService.login(this.form.getRawValue()).subscribe({
      next: () => {
        void this.router.navigate(['/dashboard']);
      },
      error: (error: unknown) => {
        this.submitting.set(false);
        this.errorMessage.set(this.loginErrorOf(error));
      },
    });
  }

  private loginErrorOf(error: unknown): string {
    if (error instanceof HttpErrorResponse && error.status === 401) {
      return this.translate.instant('auth.login.invalidCredentials') as string;
    }
    if (error instanceof HttpErrorResponse && error.status === 403) {
      const detail =
        translatedErrorMessage(error, this.translate) ??
        (error.error as ProblemDetails | null)?.detail;
      if (detail) {
        return detail;
      }
    }
    return resolveHttpErrorMessage(error, this.translate);
  }
}
