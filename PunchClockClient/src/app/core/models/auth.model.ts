import { User, UserRole } from './user.model';

export interface AuthResponse {
  accessToken: string;
  refreshToken: string;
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
  role: UserRole;
}

export interface UpdateProfileRequest {
  fullName: string;
  phoneNumber: string | null;
  currentPassword?: string;
  newPassword?: string;
}

export interface ProblemDetails {
  title?: string;
  status?: number;
  detail?: string;
  errors?: { field: string; message: string }[];
}
