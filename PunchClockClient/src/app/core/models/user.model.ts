export type UserRole = 'Admin' | 'User' | 'Manager';

export const USER_ROLES: readonly UserRole[] = ['User', 'Admin'];

export const EMPLOYEE_ROLES: readonly UserRole[] = ['User', 'Manager', 'Admin'];

export interface User {
  id: string;
  fullName: string;
  email: string;
  phoneNumber: string | null;
  roles: UserRole[];
}
