import { Routes } from '@angular/router';
import { authGuard } from './core/guards/auth.guard';
import { guestGuard } from './core/guards/guest.guard';
import { registrationGuard } from './core/guards/registration.guard';
import { roleGuard } from './core/guards/role.guard';
import { COMPANY_ROLES, REVIEWER_ROLES } from './core/models/user.model';

export const routes: Routes = [
  {
    path: 'login',
    canActivate: [guestGuard],
    loadComponent: () =>
      import('./features/auth/login/login.component').then((m) => m.LoginComponent),
  },
  {
    path: 'register',
    canActivate: [guestGuard, registrationGuard],
    loadComponent: () =>
      import('./features/auth/register/register.component').then((m) => m.RegisterComponent),
  },
  {
    path: '',
    canActivate: [authGuard],
    loadComponent: () =>
      import('./layout/main-layout/main-layout.component').then((m) => m.MainLayoutComponent),
    children: [
      {
        path: 'dashboard',
        loadComponent: () =>
          import('./features/dashboard/dashboard/dashboard.component').then(
            (m) => m.DashboardComponent,
          ),
      },
      {
        path: 'team-dashboard',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import('./features/team-dashboard/team-dashboard-page/team-dashboard-page.component').then(
            (m) => m.TeamDashboardPageComponent,
          ),
      },
      {
        path: 'punch',
        loadComponent: () =>
          import('./features/punch/punch/punch.component').then((m) => m.PunchComponent),
      },
      {
        path: 'timesheet',
        loadComponent: () =>
          import('./features/timesheet/timesheet-page/timesheet-page.component').then(
            (m) => m.TimesheetPageComponent,
          ),
      },
      {
        path: 'hour-bank',
        loadComponent: () =>
          import('./features/hour-bank/hour-bank-page/hour-bank-page.component').then(
            (m) => m.HourBankPageComponent,
          ),
      },
      {
        path: 'adjustments/review',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import(
            './features/adjustments/adjustment-review-list/adjustment-review-list.component'
          ).then((m) => m.AdjustmentReviewListComponent),
      },
      {
        path: 'adjustments/review/:id',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import(
            './features/adjustments/adjustment-review-detail/adjustment-review-detail.component'
          ).then((m) => m.AdjustmentReviewDetailComponent),
      },
      {
        path: 'adjustments/new',
        loadComponent: () =>
          import('./features/adjustments/adjustment-form/adjustment-form.component').then(
            (m) => m.AdjustmentFormComponent,
          ),
      },
      {
        path: 'adjustments',
        loadComponent: () =>
          import('./features/adjustments/adjustment-list/adjustment-list.component').then(
            (m) => m.AdjustmentListComponent,
          ),
      },
      {
        path: 'absences/new',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/absences/absence-form/absence-form.component').then(
            (m) => m.AbsenceFormComponent,
          ),
      },
      {
        path: 'absences',
        loadComponent: () =>
          import('./features/absences/absence-list/absence-list.component').then(
            (m) => m.AbsenceListComponent,
          ),
      },
      {
        path: 'holidays',
        loadComponent: () =>
          import('./features/holidays/holiday-list/holiday-list.component').then(
            (m) => m.HolidayListComponent,
          ),
      },
      {
        path: 'closures',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/closures/closure-list/closure-list.component').then(
            (m) => m.ClosureListComponent,
          ),
      },
      {
        path: 'closures/:month',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/closures/closure-detail/closure-detail.component').then(
            (m) => m.ClosureDetailComponent,
          ),
      },
      {
        path: 'reports',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import('./features/reports/reports-shell/reports-shell.component').then(
            (m) => m.ReportsShellComponent,
          ),
        children: [
          { path: '', pathMatch: 'full', redirectTo: 'monthly-summary' },
          {
            path: 'monthly-summary',
            loadComponent: () =>
              import(
                './features/reports/monthly-summary-report/monthly-summary-report.component'
              ).then((m) => m.MonthlySummaryReportComponent),
          },
          {
            path: 'occurrences',
            loadComponent: () =>
              import('./features/reports/occurrences-report/occurrences-report.component').then(
                (m) => m.OccurrencesReportComponent,
              ),
          },
          {
            path: 'hour-bank',
            loadComponent: () =>
              import('./features/reports/hour-bank-report/hour-bank-report.component').then(
                (m) => m.HourBankReportComponent,
              ),
          },
        ],
      },
      {
        path: 'inconsistencies',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import('./features/inconsistencies/inconsistency-list/inconsistency-list.component').then(
            (m) => m.InconsistencyListComponent,
          ),
      },
      {
        path: 'location-review',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import('./features/geolocation/location-review/location-review.component').then(
            (m) => m.LocationReviewComponent,
          ),
      },
      {
        path: 'geolocation',
        canActivate: [roleGuard],
        data: { roles: ['Admin'] },
        loadComponent: () =>
          import('./features/geolocation/geolocation-settings/geolocation-settings.component').then(
            (m) => m.GeolocationSettingsComponent,
          ),
      },
      {
        path: 'audit',
        canActivate: [roleGuard],
        data: { roles: ['Admin'] },
        loadComponent: () =>
          import('./features/audit/audit-log-list/audit-log-list.component').then(
            (m) => m.AuditLogListComponent,
          ),
      },
      {
        path: 'employees',
        canActivate: [roleGuard],
        data: { roles: REVIEWER_ROLES },
        loadComponent: () =>
          import('./features/employees/employee-list/employee-list.component').then(
            (m) => m.EmployeeListComponent,
          ),
      },
      {
        path: 'employees/new',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/employees/employee-form/employee-form.component').then(
            (m) => m.EmployeeFormComponent,
          ),
      },
      {
        path: 'employees/:id',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/employees/employee-form/employee-form.component').then(
            (m) => m.EmployeeFormComponent,
          ),
      },
      {
        path: 'schedules',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/schedules/schedule-list/schedule-list.component').then(
            (m) => m.ScheduleListComponent,
          ),
      },
      {
        path: 'schedules/:userId',
        canActivate: [roleGuard],
        data: { roles: COMPANY_ROLES },
        loadComponent: () =>
          import('./features/schedules/schedule-edit/schedule-edit.component').then(
            (m) => m.ScheduleEditComponent,
          ),
      },
      {
        path: 'notifications',
        loadComponent: () =>
          import('./features/notifications/notification-list/notification-list.component').then(
            (m) => m.NotificationListComponent,
          ),
      },
      {
        path: 'profile',
        loadComponent: () =>
          import('./features/profile/profile/profile.component').then((m) => m.ProfileComponent),
      },
      { path: '', pathMatch: 'full', redirectTo: 'dashboard' },
    ],
  },
  { path: '**', redirectTo: 'login' },
];
