export type UserRole = 'Admin' | 'User';

export const USER_ROLES: readonly UserRole[] = ['User', 'Admin'];

export interface User {
  id: string;
  fullName: string;
  email: string;
  phoneNumber: string | null;
  roles: UserRole[];
}
