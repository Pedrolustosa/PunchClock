import { HttpErrorResponse } from '@angular/common/http';
import { Component, DestroyRef, inject, signal } from '@angular/core';
import { takeUntilDestroyed } from '@angular/core/rxjs-interop';
import { NonNullableFormBuilder, ReactiveFormsModule, Validators } from '@angular/forms';
import { RouterLink } from '@angular/router';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { environment } from '../../../../environments/environment';
import { ProblemDetails } from '../../../core/models/auth.model';
import { AuthService } from '../../../core/services/auth.service';
import { FieldError, fieldError } from '../../../core/utils/form-errors';
import { resolveHttpErrorMessage, translatedErrorMessage } from '../../../core/utils/http-error';
import {
  PHONE_PATTERN,
  matchesSibling,
  passwordStrength,
} from '../../../core/validators/password.validators';
import { LanguageSwitcherComponent } from '../../../shared/language-switcher/language-switcher.component';

type RegisterField =
  | 'fullName'
  | 'email'
  | 'phoneNumber'
  | 'password'
  | 'confirmPassword';

@Component({
  selector: 'app-register',
  imports: [ReactiveFormsModule, RouterLink, TranslatePipe, LanguageSwitcherComponent],
  templateUrl: './register.component.html',
  styleUrl: './register.component.scss',
})
export class RegisterComponent {
  private readonly formBuilder = inject(NonNullableFormBuilder);
  private readonly authService = inject(AuthService);
  private readonly translate = inject(TranslateService);
  private readonly destroyRef = inject(DestroyRef);

  protected readonly appName = environment.appName;
  protected readonly submitting = signal(false);
  protected readonly errorMessage = signal<string | null>(null);
  protected readonly submitted = signal(false);

  protected readonly form = this.formBuilder.group({
    fullName: ['', [Validators.required, Validators.maxLength(150)]],
    email: ['', [Validators.required, Validators.email]],
    phoneNumber: ['', [Validators.maxLength(30), Validators.pattern(PHONE_PATTERN)]],
    password: ['', [Validators.required, Validators.minLength(8), passwordStrength]],
    confirmPassword: ['', [Validators.required, matchesSibling('password')]],
  });

  constructor() {
    this.form.controls.password.valueChanges
      .pipe(takeUntilDestroyed(this.destroyRef))
      .subscribe(() => this.form.controls.confirmPassword.updateValueAndValidity());
  }

  protected errorOf(name: RegisterField): FieldError | null {
    return fieldError(this.form.controls[name]);
  }

  protected submit(): void {
    if (this.form.invalid) {
      this.form.markAllAsTouched();
      return;
    }

    const { fullName, email, phoneNumber, password } = this.form.getRawValue();
    this.submitting.set(true);
    this.errorMessage.set(null);

    this.authService
      .register({
        fullName: fullName.trim(),
        email: email.trim(),
        phoneNumber: phoneNumber.trim() || null,
        password,
      })
      .subscribe({
        next: () => {
          this.submitting.set(false);
          this.submitted.set(true);
          this.form.reset();
        },
        error: (error: unknown) => {
          this.submitting.set(false);
          this.errorMessage.set(this.registerErrorOf(error));
        },
      });
  }

  private registerErrorOf(error: unknown): string {
    if (error instanceof HttpErrorResponse && error.status === 403) {
      const translated = translatedErrorMessage(error, this.translate);
      if (translated) {
        return translated;
      }
      const problem = error.error as ProblemDetails | null;
      const domainError = problem?.errors?.find((item) => item.field === 'email');
      return domainError?.message ?? (this.translate.instant('auth.register.disabled') as string);
    }
    return resolveHttpErrorMessage(error, this.translate);
  }
}
