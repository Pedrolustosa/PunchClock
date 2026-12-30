import { AuthResponse } from '../app/core/models/auth.model';
import { User, UserRole } from '../app/core/models/user.model';

export function makeUser(roles: UserRole[] = ['User']): User {
  return { id: 'u1', fullName: 'Ana Souza', email: 'ana@punchclock.dev', phoneNumber: null, roles };
}

export function makeSession(accessToken: string, roles: UserRole[] = ['User']): AuthResponse {
  return { accessToken, user: makeUser(roles) };
}
