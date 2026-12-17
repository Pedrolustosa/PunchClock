import { AbstractControl } from '@angular/forms';

export interface FieldError {
  key: string;
  params?: Record<string, unknown>;
}

export function fieldError(control: AbstractControl | null): FieldError | null {
  if (!control || !control.errors || !(control.touched || control.dirty)) {
    return null;
  }

  const errors = control.errors;
  if (errors['required']) {
    return { key: 'validation.required' };
  }
  if (errors['email']) {
    return { key: 'validation.email' };
  }
  if (errors['minlength']) {
    return {
      key: 'validation.minLength',
      params: { min: errors['minlength'].requiredLength },
    };
  }
  if (errors['maxlength']) {
    return {
      key: 'validation.maxLength',
      params: { max: errors['maxlength'].requiredLength },
    };
  }
  if (errors['pattern']) {
    return { key: 'validation.phone' };
  }
  if (errors['uppercase']) {
    return { key: 'validation.passwordUppercase' };
  }
  if (errors['lowercase']) {
    return { key: 'validation.passwordLowercase' };
  }
  if (errors['number']) {
    return { key: 'validation.passwordNumber' };
  }
  if (errors['mismatch']) {
    return { key: 'validation.passwordMismatch' };
  }
  return null;
}
