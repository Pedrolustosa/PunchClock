import { AuthResponse } from '../app/core/models/auth.model';
import { Profile } from '../app/core/models/profile.model';
import { User, UserRole } from '../app/core/models/user.model';

export function makeUser(roles: UserRole[] = ['Employee']): User {
  return { id: 'u1', fullName: 'Ana Souza', email: 'ana@punchclock.dev', phoneNumber: null, roles };
}

export function makeSession(accessToken: string, roles: UserRole[] = ['Employee']): AuthResponse {
  return { accessToken, user: makeUser(roles) };
}

export function makeProfile(values: Partial<Profile> = {}): Profile {
  return { ...makeUser(), workTimeZone: 'America/Recife', ...values };
}
