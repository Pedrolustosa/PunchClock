import { HttpClient } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, tap } from 'rxjs';
import { environment } from '../../../environments/environment';
import { UpdateProfileRequest } from '../../core/models/auth.model';
import { User } from '../../core/models/user.model';
import { AuthService } from '../../core/services/auth.service';

@Injectable({ providedIn: 'root' })
export class ProfileService {
  private readonly http = inject(HttpClient);
  private readonly authService = inject(AuthService);
  private readonly url = `${environment.apiUrl}/api/users/me`;

  load(): Observable<User> {
    return this.http.get<User>(this.url).pipe(tap((user) => this.authService.setUser(user)));
  }

  update(payload: UpdateProfileRequest): Observable<User> {
    return this.http.put<User>(this.url, payload).pipe(tap((user) => this.authService.setUser(user)));
  }
}
