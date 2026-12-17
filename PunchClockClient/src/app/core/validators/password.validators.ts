import { AbstractControl, ValidationErrors, ValidatorFn } from '@angular/forms';

export const PHONE_PATTERN = /^\+?[0-9()\-\s]{8,30}$/;

export const passwordStrength: ValidatorFn = (control: AbstractControl): ValidationErrors | null => {
  const value = control.value as string | null;
  if (!value) {
    return null;
  }
  const errors: ValidationErrors = {};
  if (!/[A-Z]/.test(value)) {
    errors['uppercase'] = true;
  }
  if (!/[a-z]/.test(value)) {
    errors['lowercase'] = true;
  }
  if (!/[0-9]/.test(value)) {
    errors['number'] = true;
  }
  return Object.keys(errors).length > 0 ? errors : null;
};

export function matchesSibling(siblingName: string): ValidatorFn {
  return (control: AbstractControl): ValidationErrors | null => {
    const sibling = control.parent?.get(siblingName);
    if (!sibling || !control.value) {
      return null;
    }
    return sibling.value === control.value ? null : { mismatch: true };
  };
}
