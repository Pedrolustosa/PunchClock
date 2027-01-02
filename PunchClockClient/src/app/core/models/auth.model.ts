import { User } from './user.model';

export interface AuthResponse {
  accessToken: string;
  user: User;
}

export interface LoginRequest {
  email: string;
  password: string;
}

export interface RegisterRequest {
  fullName: string;
  email: string;
  phoneNumber: string | null;
  password: string;
}

export interface RegistrationResult extends User {
  registrationStatus: 'Approved' | 'Pending' | 'Rejected';
  message: string;
}

export interface RegistrationStatusResponse {
  enabled: boolean;
}

export interface UpdateProfileRequest {
  fullName: string;
  phoneNumber: string | null;
  currentPassword?: string;
  newPassword?: string;
}

export type ProblemParams = Record<string, string | number>;

export interface ProblemDetails {
  title?: string;
  status?: number;
  detail?: string;
  errors?: { field: string; message: string }[];
  code?: string;
  params?: ProblemParams;
}
