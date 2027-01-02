from datetime import timedelta
from typing import Annotated
from zoneinfo import ZoneInfo

from fastapi import Depends
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from punch_clock.core.anonymization import build_anonymize_employee_handler
from punch_clock.core.config import Settings, get_settings
from punch_clock.core.database import SqlAlchemyUnitOfWork, get_session
from punch_clock.modules.absences.application.handlers.create_absence_handler import (
    CreateAbsenceHandler,
)
from punch_clock.modules.absences.application.handlers.delete_absence_handler import (
    DeleteAbsenceHandler,
)
from punch_clock.modules.absences.application.handlers.list_absences_handler import (
    ListAbsencesHandler,
)
from punch_clock.modules.absences.application.handlers.list_my_absences_handler import (
    ListMyAbsencesHandler,
)
from punch_clock.modules.absences.application.ports.absence_repository import AbsenceRepository
from punch_clock.modules.absences.infrastructure.absence_repository import (
    SqlAlchemyAbsenceRepository,
)
from punch_clock.modules.adjustments.application.handlers.approve_adjustment_handler import (
    ApproveAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.cancel_adjustment_handler import (
    CancelAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.create_adjustment_handler import (
    CreateAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_adjustment_detail_handler import (
    GetAdjustmentDetailHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_my_adjustment_handler import (
    GetMyAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.handlers.get_pending_count_handler import (
    GetPendingCountHandler,
)
from punch_clock.modules.adjustments.application.handlers.list_all_adjustments_handler import (
    ListAllAdjustmentsHandler,
)
from punch_clock.modules.adjustments.application.handlers.list_my_adjustments_handler import (
    ListMyAdjustmentsHandler,
)
from punch_clock.modules.adjustments.application.handlers.reject_adjustment_handler import (
    RejectAdjustmentHandler,
)
from punch_clock.modules.adjustments.application.ports.adjustment_repository import (
    AdjustmentRepository,
)
from punch_clock.modules.adjustments.infrastructure.adjustment_repository import (
    SqlAlchemyAdjustmentRepository,
)
from punch_clock.modules.audit.application.handlers.list_audit_actions_handler import (
    ListAuditActionsHandler,
)
from punch_clock.modules.audit.application.handlers.list_audit_logs_handler import (
    ListAuditLogsHandler,
)
from punch_clock.modules.audit.application.ports.audit_log_repository import AuditLogRepository
from punch_clock.modules.audit.application.services.audit_logger_service import (
    AuditLoggerService,
)
from punch_clock.modules.audit.infrastructure.audit_log_repository import (
    SqlAlchemyAuditLogRepository,
)
from punch_clock.modules.auth.application.handlers.authenticate_handler import (
    AuthenticateHandler,
)
from punch_clock.modules.auth.application.handlers.get_registration_status_handler import (
    GetRegistrationStatusHandler,
)
from punch_clock.modules.auth.application.handlers.login_handler import LoginHandler
from punch_clock.modules.auth.application.handlers.logout_handler import LogoutHandler
from punch_clock.modules.auth.application.handlers.refresh_token_handler import (
    RefreshTokenHandler,
)
from punch_clock.modules.auth.application.handlers.register_handler import RegisterHandler
from punch_clock.modules.auth.application.ports.attempt_limiter import AttemptLimiter
from punch_clock.modules.auth.application.ports.password_hasher import PasswordHasher
from punch_clock.modules.auth.application.ports.refresh_token_repository import (
    RefreshTokenRepository,
)
from punch_clock.modules.auth.application.ports.token_service import TokenService
from punch_clock.modules.auth.infrastructure.argon2_password_hasher import Argon2PasswordHasher
from punch_clock.modules.auth.infrastructure.jwt_token_service import JwtTokenService
from punch_clock.modules.auth.infrastructure.refresh_token_repository import (
    SqlAlchemyRefreshTokenRepository,
)
from punch_clock.modules.auth.infrastructure.sql_attempt_limiter import SqlAlchemyAttemptLimiter
from punch_clock.modules.closures.application.handlers.close_month_handler import (
    CloseMonthHandler,
)
from punch_clock.modules.closures.application.handlers.get_closure_handler import (
    GetClosureHandler,
)
from punch_clock.modules.closures.application.handlers.list_closures_handler import (
    ListClosuresHandler,
)
from punch_clock.modules.closures.application.handlers.preview_closure_handler import (
    PreviewClosureHandler,
)
from punch_clock.modules.closures.application.handlers.reopen_month_handler import (
    ReopenMonthHandler,
)
from punch_clock.modules.closures.application.ports.closure_repository import ClosureRepository
from punch_clock.modules.closures.application.snapshot_builder import SnapshotBuilder
from punch_clock.modules.closures.infrastructure.closed_balance_reader import (
    ClosedBalanceReaderImpl,
)
from punch_clock.modules.closures.infrastructure.closed_month_reader import (
    ClosedMonthReaderImpl,
)
from punch_clock.modules.closures.infrastructure.closure_repository import (
    SqlAlchemyClosureRepository,
)
from punch_clock.modules.closures.infrastructure.sqlalchemy_month_lock import (
    SqlAlchemyMonthLock,
)
from punch_clock.modules.exports.application.export_finisher import ExportFinisher
from punch_clock.modules.exports.application.handlers.export_balances_handler import (
    ExportBalancesHandler,
)
from punch_clock.modules.exports.application.handlers.export_monthly_summary_handler import (
    ExportMonthlySummaryHandler,
)
from punch_clock.modules.exports.application.handlers.export_occurrences_handler import (
    ExportOccurrencesHandler,
)
from punch_clock.modules.exports.application.handlers.export_timesheet_handler import (
    ExportTimesheetHandler,
)
from punch_clock.modules.exports.application.ports.writer_selector import WriterSelector
from punch_clock.modules.exports.infrastructure.writers.writer_selector import (
    DocumentWriterSelector,
)
from punch_clock.modules.geolocation.application.handlers.acknowledge_notice_handler import (
    AcknowledgeNoticeHandler,
)
from punch_clock.modules.geolocation.application.handlers.change_mode_handler import (
    ChangeModeHandler,
)
from punch_clock.modules.geolocation.application.handlers.create_work_site_handler import (
    CreateWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.handlers.delete_work_site_handler import (
    DeleteWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.handlers.get_settings_handler import (
    GetSettingsHandler,
)
from punch_clock.modules.geolocation.application.handlers.list_punch_locations_handler import (
    ListPunchLocationsHandler,
)
from punch_clock.modules.geolocation.application.handlers.list_work_sites_handler import (
    ListWorkSitesHandler,
)
from punch_clock.modules.geolocation.application.handlers.purge_handler import PurgeHandler
from punch_clock.modules.geolocation.application.handlers.update_work_site_handler import (
    UpdateWorkSiteHandler,
)
from punch_clock.modules.geolocation.application.ports.acknowledgement_repository import (
    AcknowledgementRepository,
)
from punch_clock.modules.geolocation.application.ports.geolocation_settings_repository import (
    GeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.application.ports.punch_location_repository import (
    PunchLocationRepository,
)
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.application.services.punch_location_policy_service import (
    PunchLocationPolicyService,
)
from punch_clock.modules.geolocation.infrastructure.acknowledgement_repository import (
    SqlAlchemyAcknowledgementRepository,
)
from punch_clock.modules.geolocation.infrastructure.geolocation_settings_repository import (
    SqlAlchemyGeolocationSettingsRepository,
)
from punch_clock.modules.geolocation.infrastructure.punch_location_repository import (
    SqlAlchemyPunchLocationRepository,
)
from punch_clock.modules.geolocation.infrastructure.reader import SqlAlchemyPunchLocationReader
from punch_clock.modules.geolocation.infrastructure.work_site_repository import (
    SqlAlchemyWorkSiteRepository,
)
from punch_clock.modules.holidays.application.handlers.create_holiday_handler import (
    CreateHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.delete_holiday_handler import (
    DeleteHolidayHandler,
)
from punch_clock.modules.holidays.application.handlers.import_national_holidays_handler import (
    ImportNationalHolidaysHandler,
)
from punch_clock.modules.holidays.application.handlers.list_holidays_handler import (
    ListHolidaysHandler,
)
from punch_clock.modules.holidays.application.ports.holiday_repository import HolidayRepository
from punch_clock.modules.holidays.infrastructure.holiday_repository import (
    SqlAlchemyHolidayRepository,
)
from punch_clock.modules.hour_bank.application.handlers.create_hour_bank_entry_handler import (
    CreateHourBankEntryHandler,
)
from punch_clock.modules.hour_bank.application.handlers.get_hour_bank_handler import (
    GetHourBankHandler,
)
from punch_clock.modules.hour_bank.application.hour_bank_calculator import HourBankCalculator
from punch_clock.modules.hour_bank.application.ports.closed_balance_reader import (
    ClosedBalanceReader,
)
from punch_clock.modules.hour_bank.application.ports.hour_bank_entry_repository import (
    HourBankEntryRepository,
)
from punch_clock.modules.hour_bank.infrastructure.hour_bank_entry_repository import (
    SqlAlchemyHourBankEntryRepository,
)
from punch_clock.modules.inconsistencies.application.handlers.dismiss_finding_handler import (
    DismissFindingHandler,
)
from punch_clock.modules.inconsistencies.application.handlers.explain_finding_handler import (
    ExplainFindingHandler,
)
from punch_clock.modules.inconsistencies.application.handlers.list_findings_handler import (
    ListFindingsHandler,
)
from punch_clock.modules.inconsistencies.application.handlers.restore_finding_handler import (
    RestoreFindingHandler,
)
from punch_clock.modules.inconsistencies.application.ports.dismissal_repository import (
    DismissalRepository,
)
from punch_clock.modules.inconsistencies.application.ports.finding_explainer import FindingExplainer
from punch_clock.modules.inconsistencies.application.ports.finding_input_reader import (
    FindingInputReader,
)
from punch_clock.modules.inconsistencies.application.services.finding_service import FindingService
from punch_clock.modules.inconsistencies.infrastructure.dismissal_repository import (
    SqlAlchemyDismissalRepository,
)
from punch_clock.modules.inconsistencies.infrastructure.explainer_factory import (
    create_explainer,
    is_explainer_enabled,
)
from punch_clock.modules.inconsistencies.infrastructure.sql_finding_input_reader import (
    SqlFindingInputReader,
)
from punch_clock.modules.notifications.application.handlers.get_unread_count_handler import (
    GetUnreadCountHandler,
)
from punch_clock.modules.notifications.application.handlers.list_my_notifications_handler import (
    ListMyNotificationsHandler,
)
from punch_clock.modules.notifications.application.handlers.mark_all_read_handler import (
    MarkAllReadHandler,
)
from punch_clock.modules.notifications.application.handlers.mark_notification_read_handler import (
    MarkNotificationReadHandler,
)
from punch_clock.modules.notifications.application.incomplete_day_checker import (
    IncompleteDayChecker,
)
from punch_clock.modules.notifications.application.ports.notification_repository import (
    NotificationRepository,
)
from punch_clock.modules.notifications.application.services.notification_publisher_service import (
    NotificationPublisherService,
)
from punch_clock.modules.notifications.infrastructure.notification_repository import (
    SqlAlchemyNotificationRepository,
)
from punch_clock.modules.punches.application.handlers.get_today_punches_handler import (
    GetTodayPunchesHandler,
)
from punch_clock.modules.punches.application.handlers.register_punch_handler import (
    RegisterPunchHandler,
)
from punch_clock.modules.punches.application.ports.punch_corrector import PunchCorrector
from punch_clock.modules.punches.application.ports.punch_repository import PunchRepository
from punch_clock.modules.punches.infrastructure.punch_corrector import SqlAlchemyPunchCorrector
from punch_clock.modules.punches.infrastructure.punch_repository import SqlAlchemyPunchRepository
from punch_clock.modules.reports.application.handlers.balances_handler import BalancesHandler
from punch_clock.modules.reports.application.handlers.monthly_summary_handler import (
    MonthlySummaryHandler,
)
from punch_clock.modules.reports.application.handlers.occurrences_handler import (
    OccurrencesHandler,
)
from punch_clock.modules.reports.application.handlers.report_filters_handler import (
    ReportFiltersHandler,
)
from punch_clock.modules.roles.application.handlers.list_roles_handler import ListRolesHandler
from punch_clock.modules.roles.application.ports.role_repository import RoleRepository
from punch_clock.modules.roles.infrastructure.role_repository import SqlAlchemyRoleRepository
from punch_clock.modules.schedules.application.handlers.get_employee_schedule_handler import (
    GetEmployeeScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.get_my_schedule_handler import (
    GetMyScheduleHandler,
)
from punch_clock.modules.schedules.application.handlers.get_schedule_history_handler import (
    GetScheduleHistoryHandler,
)
from punch_clock.modules.schedules.application.handlers.list_schedules_handler import (
    ListSchedulesHandler,
)
from punch_clock.modules.schedules.application.handlers.upsert_schedule_handler import (
    UpsertScheduleHandler,
)
from punch_clock.modules.schedules.application.ports.schedule_repository import (
    ScheduleRepository,
)
from punch_clock.modules.schedules.infrastructure.schedule_repository import (
    SqlAlchemyScheduleRepository,
)
from punch_clock.modules.team_dashboard.application.handlers.get_team_summary_handler import (
    GetTeamSummaryHandler,
)
from punch_clock.modules.team_dashboard.application.handlers.get_team_today_handler import (
    GetTeamTodayHandler,
)
from punch_clock.modules.timesheets.application.handlers.get_employee_timesheet_handler import (
    GetEmployeeTimesheetHandler,
)
from punch_clock.modules.timesheets.application.handlers.get_my_timesheet_handler import (
    GetMyTimesheetHandler,
)
from punch_clock.modules.timesheets.application.ports.closed_month_reader import (
    ClosedMonthReader,
)
from punch_clock.modules.timesheets.application.timesheet_service import TimesheetService
from punch_clock.modules.users.application.handlers.anonymize_employee_handler import (
    AnonymizeEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.approve_employee_handler import (
    ApproveEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.assign_role_handler import AssignRoleHandler
from punch_clock.modules.users.application.handlers.create_employee_handler import (
    CreateEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.get_employee_handler import GetEmployeeHandler
from punch_clock.modules.users.application.handlers.get_profile_handler import GetProfileHandler
from punch_clock.modules.users.application.handlers.list_employees_handler import (
    ListEmployeesHandler,
)
from punch_clock.modules.users.application.handlers.list_managers_handler import (
    ListManagersHandler,
)
from punch_clock.modules.users.application.handlers.reject_employee_handler import (
    RejectEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.remove_role_handler import RemoveRoleHandler
from punch_clock.modules.users.application.handlers.set_employee_active_handler import (
    SetEmployeeActiveHandler,
)
from punch_clock.modules.users.application.handlers.update_employee_handler import (
    UpdateEmployeeHandler,
)
from punch_clock.modules.users.application.handlers.update_profile_handler import (
    UpdateProfileHandler,
)
from punch_clock.modules.users.application.ports.session_revoker import SessionRevoker
from punch_clock.modules.users.application.ports.user_repository import UserRepository
from punch_clock.modules.users.infrastructure.refresh_token_session_revoker import (
    RefreshTokenSessionRevoker,
)
from punch_clock.modules.users.infrastructure.team_access import SqlAlchemyTeamAccess
from punch_clock.modules.users.infrastructure.user_repository import SqlAlchemyUserRepository
from punch_clock.shared.audit import AuditLogger
from punch_clock.shared.clock import Clock, SystemClock
from punch_clock.shared.geolocation import PunchLocationPolicy, PunchLocationReader
from punch_clock.shared.month_lock import MonthLock
from punch_clock.shared.notifications import NotificationPublisher
from punch_clock.shared.team_access import TeamAccess
from punch_clock.shared.unit_of_work import UnitOfWork

SettingsDep = Annotated[Settings, Depends(get_settings)]
SessionDep = Annotated[AsyncSession, Depends(get_session)]


def get_unit_of_work(session: SessionDep) -> UnitOfWork:
    return SqlAlchemyUnitOfWork(session)


def get_user_repository(session: SessionDep) -> UserRepository:
    return SqlAlchemyUserRepository(session)


def get_role_repository(session: SessionDep) -> RoleRepository:
    return SqlAlchemyRoleRepository(session)


def get_refresh_token_repository(session: SessionDep) -> RefreshTokenRepository:
    return SqlAlchemyRefreshTokenRepository(session)


def get_password_hasher() -> PasswordHasher:
    return Argon2PasswordHasher()


def get_token_service(settings: SettingsDep) -> TokenService:
    return JwtTokenService(settings)


def get_punch_repository(session: SessionDep) -> PunchRepository:
    return SqlAlchemyPunchRepository(session)


def get_schedule_repository(session: SessionDep) -> ScheduleRepository:
    return SqlAlchemyScheduleRepository(session)


def get_clock() -> Clock:
    return SystemClock()


def get_work_time_zone(settings: SettingsDep) -> ZoneInfo:
    return ZoneInfo(settings.work_time_zone)


UnitOfWorkDep = Annotated[UnitOfWork, Depends(get_unit_of_work)]
UserRepositoryDep = Annotated[UserRepository, Depends(get_user_repository)]
RoleRepositoryDep = Annotated[RoleRepository, Depends(get_role_repository)]
RefreshTokenRepositoryDep = Annotated[RefreshTokenRepository, Depends(get_refresh_token_repository)]
PasswordHasherDep = Annotated[PasswordHasher, Depends(get_password_hasher)]
TokenServiceDep = Annotated[TokenService, Depends(get_token_service)]
PunchRepositoryDep = Annotated[PunchRepository, Depends(get_punch_repository)]
ScheduleRepositoryDep = Annotated[ScheduleRepository, Depends(get_schedule_repository)]
ClockDep = Annotated[Clock, Depends(get_clock)]
WorkTimeZoneDep = Annotated[ZoneInfo, Depends(get_work_time_zone)]


def get_team_access(session: SessionDep) -> TeamAccess:
    return SqlAlchemyTeamAccess(session)


TeamAccessDep = Annotated[TeamAccess, Depends(get_team_access)]


def get_audit_log_repository(session: SessionDep) -> AuditLogRepository:
    return SqlAlchemyAuditLogRepository(session)


AuditLogRepositoryDep = Annotated[AuditLogRepository, Depends(get_audit_log_repository)]


def get_audit_logger(
    users: UserRepositoryDep, logs: AuditLogRepositoryDep, clock: ClockDep
) -> AuditLogger:
    return AuditLoggerService(users, logs, clock)


AuditLoggerDep = Annotated[AuditLogger, Depends(get_audit_logger)]


def get_notification_repository(session: SessionDep) -> NotificationRepository:
    return SqlAlchemyNotificationRepository(session)


NotificationRepositoryDep = Annotated[NotificationRepository, Depends(get_notification_repository)]


def get_notification_publisher(
    users: UserRepositoryDep, notifications: NotificationRepositoryDep, clock: ClockDep
) -> NotificationPublisher:
    return NotificationPublisherService(users, notifications, clock)


NotificationPublisherDep = Annotated[NotificationPublisher, Depends(get_notification_publisher)]


def get_session_revoker(
    refresh_tokens: RefreshTokenRepositoryDep,
    tokens: TokenServiceDep,
    clock: ClockDep,
) -> SessionRevoker:
    return RefreshTokenSessionRevoker(refresh_tokens, tokens, clock)


SessionRevokerDep = Annotated[SessionRevoker, Depends(get_session_revoker)]


EXPLAIN_LIMIT_WINDOW = timedelta(hours=1)


def attempt_sessions(session: AsyncSession) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(session.bind, expire_on_commit=False)


def get_login_email_limiter(
    session: SessionDep, clock: ClockDep, settings: SettingsDep
) -> AttemptLimiter:
    return SqlAlchemyAttemptLimiter(
        attempt_sessions(session),
        settings.login_max_attempts_per_email,
        timedelta(minutes=settings.login_attempt_window_minutes),
        clock,
    )


def get_login_address_limiter(
    session: SessionDep, clock: ClockDep, settings: SettingsDep
) -> AttemptLimiter:
    return SqlAlchemyAttemptLimiter(
        attempt_sessions(session),
        settings.login_max_attempts_per_address,
        timedelta(minutes=settings.login_attempt_window_minutes),
        clock,
    )


def get_registration_limiter(
    session: SessionDep, clock: ClockDep, settings: SettingsDep
) -> AttemptLimiter:
    return SqlAlchemyAttemptLimiter(
        attempt_sessions(session),
        settings.registration_max_attempts_per_address,
        timedelta(minutes=settings.registration_window_minutes),
        clock,
    )


LoginEmailLimiterDep = Annotated[AttemptLimiter, Depends(get_login_email_limiter)]
LoginAddressLimiterDep = Annotated[AttemptLimiter, Depends(get_login_address_limiter)]
RegistrationLimiterDep = Annotated[AttemptLimiter, Depends(get_registration_limiter)]


def get_explain_limiter(
    session: SessionDep, clock: ClockDep, settings: SettingsDep
) -> AttemptLimiter:
    return SqlAlchemyAttemptLimiter(
        attempt_sessions(session),
        settings.ai_explain_limit_per_hour,
        EXPLAIN_LIMIT_WINDOW,
        clock,
    )


ExplainLimiterDep = Annotated[AttemptLimiter, Depends(get_explain_limiter)]


def get_register_handler(
    users: UserRepositoryDep,
    roles: RoleRepositoryDep,
    hasher: PasswordHasherDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
    limiter: RegistrationLimiterDep,
    settings: SettingsDep,
) -> RegisterHandler:
    return RegisterHandler(
        users,
        roles,
        hasher,
        unit_of_work,
        audit,
        limiter,
        enabled=settings.allow_self_registration,
        allowed_domains=settings.self_registration_allowed_domains,
    )


def get_registration_status_handler(settings: SettingsDep) -> GetRegistrationStatusHandler:
    return GetRegistrationStatusHandler(settings.allow_self_registration)


def get_login_handler(
    users: UserRepositoryDep,
    hasher: PasswordHasherDep,
    tokens: TokenServiceDep,
    refresh_tokens: RefreshTokenRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    email_limiter: LoginEmailLimiterDep,
    address_limiter: LoginAddressLimiterDep,
    audit: AuditLoggerDep,
) -> LoginHandler:
    return LoginHandler(
        users,
        hasher,
        tokens,
        refresh_tokens,
        unit_of_work,
        email_limiter,
        address_limiter,
        audit,
    )


def get_refresh_token_handler(
    users: UserRepositoryDep,
    tokens: TokenServiceDep,
    refresh_tokens: RefreshTokenRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> RefreshTokenHandler:
    return RefreshTokenHandler(users, tokens, refresh_tokens, unit_of_work, audit)


def get_authenticate_handler(
    users: UserRepositoryDep, tokens: TokenServiceDep
) -> AuthenticateHandler:
    return AuthenticateHandler(users, tokens)


AuthenticateHandlerDep = Annotated[AuthenticateHandler, Depends(get_authenticate_handler)]


def get_logout_handler(
    tokens: TokenServiceDep,
    refresh_tokens: RefreshTokenRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> LogoutHandler:
    return LogoutHandler(tokens, refresh_tokens, unit_of_work, audit)


def get_get_profile_handler(
    users: UserRepositoryDep, time_zone: WorkTimeZoneDep
) -> GetProfileHandler:
    return GetProfileHandler(users, time_zone)


def get_update_profile_handler(
    users: UserRepositoryDep,
    hasher: PasswordHasherDep,
    sessions: SessionRevokerDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> UpdateProfileHandler:
    return UpdateProfileHandler(users, hasher, sessions, unit_of_work, audit)


def get_assign_role_handler(
    users: UserRepositoryDep,
    roles: RoleRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> AssignRoleHandler:
    return AssignRoleHandler(users, roles, unit_of_work, audit)


def get_remove_role_handler(
    users: UserRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> RemoveRoleHandler:
    return RemoveRoleHandler(users, unit_of_work, audit)


def get_list_roles_handler(roles: RoleRepositoryDep) -> ListRolesHandler:
    return ListRolesHandler(roles)


def get_list_employees_handler(
    users: UserRepositoryDep, team: TeamAccessDep
) -> ListEmployeesHandler:
    return ListEmployeesHandler(users, team)


def get_list_managers_handler(users: UserRepositoryDep) -> ListManagersHandler:
    return ListManagersHandler(users)


def get_get_employee_handler(users: UserRepositoryDep, team: TeamAccessDep) -> GetEmployeeHandler:
    return GetEmployeeHandler(users, team)


def get_create_employee_handler(
    users: UserRepositoryDep,
    roles: RoleRepositoryDep,
    hasher: PasswordHasherDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> CreateEmployeeHandler:
    return CreateEmployeeHandler(users, roles, hasher, clock, unit_of_work, audit)


def get_update_employee_handler(
    users: UserRepositoryDep,
    roles: RoleRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> UpdateEmployeeHandler:
    return UpdateEmployeeHandler(users, roles, unit_of_work, audit)


def get_set_employee_active_handler(
    users: UserRepositoryDep,
    sessions: SessionRevokerDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> SetEmployeeActiveHandler:
    return SetEmployeeActiveHandler(users, sessions, unit_of_work, audit)


def get_approve_employee_handler(
    users: UserRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> ApproveEmployeeHandler:
    return ApproveEmployeeHandler(users, unit_of_work, audit)


def get_reject_employee_handler(
    users: UserRepositoryDep,
    sessions: SessionRevokerDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> RejectEmployeeHandler:
    return RejectEmployeeHandler(users, sessions, unit_of_work, audit)


def get_work_site_repository(session: SessionDep) -> WorkSiteRepository:
    return SqlAlchemyWorkSiteRepository(session)


def get_geolocation_settings_repository(session: SessionDep) -> GeolocationSettingsRepository:
    return SqlAlchemyGeolocationSettingsRepository(session)


def get_acknowledgement_repository(session: SessionDep) -> AcknowledgementRepository:
    return SqlAlchemyAcknowledgementRepository(session)


def get_punch_location_repository(session: SessionDep) -> PunchLocationRepository:
    return SqlAlchemyPunchLocationRepository(session)


WorkSiteRepositoryDep = Annotated[WorkSiteRepository, Depends(get_work_site_repository)]
GeolocationSettingsRepositoryDep = Annotated[
    GeolocationSettingsRepository, Depends(get_geolocation_settings_repository)
]
AcknowledgementRepositoryDep = Annotated[
    AcknowledgementRepository, Depends(get_acknowledgement_repository)
]
PunchLocationRepositoryDep = Annotated[
    PunchLocationRepository, Depends(get_punch_location_repository)
]


def get_punch_location_policy(
    settings: GeolocationSettingsRepositoryDep,
    sites: WorkSiteRepositoryDep,
    acknowledgements: AcknowledgementRepositoryDep,
    locations: PunchLocationRepositoryDep,
) -> PunchLocationPolicy:
    return PunchLocationPolicyService(settings, sites, acknowledgements, locations)


def get_punch_location_reader(session: SessionDep) -> PunchLocationReader:
    return SqlAlchemyPunchLocationReader(session)


PunchLocationPolicyDep = Annotated[PunchLocationPolicy, Depends(get_punch_location_policy)]
PunchLocationReaderDep = Annotated[PunchLocationReader, Depends(get_punch_location_reader)]


def get_register_punch_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
    locations: PunchLocationPolicyDep,
) -> RegisterPunchHandler:
    return RegisterPunchHandler(users, punches, clock, time_zone, unit_of_work, locations)


def get_get_today_punches_handler(
    punches: PunchRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    locations: PunchLocationReaderDep,
) -> GetTodayPunchesHandler:
    return GetTodayPunchesHandler(punches, clock, time_zone, locations)


def get_absence_repository(session: SessionDep) -> AbsenceRepository:
    return SqlAlchemyAbsenceRepository(session)


AbsenceRepositoryDep = Annotated[AbsenceRepository, Depends(get_absence_repository)]


def get_holiday_repository(session: SessionDep) -> HolidayRepository:
    return SqlAlchemyHolidayRepository(session)


HolidayRepositoryDep = Annotated[HolidayRepository, Depends(get_holiday_repository)]


def get_month_lock(session: SessionDep) -> MonthLock:
    return SqlAlchemyMonthLock(session)


MonthLockDep = Annotated[MonthLock, Depends(get_month_lock)]


def get_closed_month_reader(session: SessionDep) -> ClosedMonthReader:
    return ClosedMonthReaderImpl(session)


ClosedMonthReaderDep = Annotated[ClosedMonthReader, Depends(get_closed_month_reader)]


def get_closed_balance_reader(session: SessionDep) -> ClosedBalanceReader:
    return ClosedBalanceReaderImpl(session)


ClosedBalanceReaderDep = Annotated[ClosedBalanceReader, Depends(get_closed_balance_reader)]


def get_timesheet_service(
    users: UserRepositoryDep,
    schedules: ScheduleRepositoryDep,
    punches: PunchRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    absences: AbsenceRepositoryDep,
    holidays: HolidayRepositoryDep,
    closed_months: ClosedMonthReaderDep,
    locations: PunchLocationReaderDep,
) -> TimesheetService:
    return TimesheetService(
        users,
        schedules,
        punches,
        clock,
        time_zone,
        absences,
        holidays,
        closed_months,
        locations,
    )


TimesheetServiceDep = Annotated[TimesheetService, Depends(get_timesheet_service)]


def get_get_my_schedule_handler(
    schedules: ScheduleRepositoryDep, clock: ClockDep, time_zone: WorkTimeZoneDep
) -> GetMyScheduleHandler:
    return GetMyScheduleHandler(schedules, clock=clock, time_zone=time_zone)


def get_get_employee_schedule_handler(
    users: UserRepositoryDep,
    schedules: ScheduleRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> GetEmployeeScheduleHandler:
    return GetEmployeeScheduleHandler(users, schedules, clock=clock, time_zone=time_zone)


def get_get_schedule_history_handler(
    users: UserRepositoryDep,
    schedules: ScheduleRepositoryDep,
) -> GetScheduleHistoryHandler:
    return GetScheduleHistoryHandler(users, schedules)


def get_list_schedules_handler(
    users: UserRepositoryDep,
    schedules: ScheduleRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> ListSchedulesHandler:
    return ListSchedulesHandler(users, schedules, clock=clock, time_zone=time_zone)


def get_upsert_schedule_handler(
    users: UserRepositoryDep,
    schedules: ScheduleRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
    notifications: NotificationPublisherDep,
    month_lock: MonthLockDep,
    time_zone: WorkTimeZoneDep,
) -> UpsertScheduleHandler:
    return UpsertScheduleHandler(
        users,
        schedules,
        clock,
        unit_of_work,
        audit,
        notifications,
        month_lock=month_lock,
        time_zone=time_zone,
    )


RegisterHandlerDep = Annotated[RegisterHandler, Depends(get_register_handler)]
GetRegistrationStatusHandlerDep = Annotated[
    GetRegistrationStatusHandler, Depends(get_registration_status_handler)
]
LoginHandlerDep = Annotated[LoginHandler, Depends(get_login_handler)]
RefreshTokenHandlerDep = Annotated[RefreshTokenHandler, Depends(get_refresh_token_handler)]
LogoutHandlerDep = Annotated[LogoutHandler, Depends(get_logout_handler)]
GetProfileHandlerDep = Annotated[GetProfileHandler, Depends(get_get_profile_handler)]
UpdateProfileHandlerDep = Annotated[UpdateProfileHandler, Depends(get_update_profile_handler)]
AssignRoleHandlerDep = Annotated[AssignRoleHandler, Depends(get_assign_role_handler)]
RemoveRoleHandlerDep = Annotated[RemoveRoleHandler, Depends(get_remove_role_handler)]
ListRolesHandlerDep = Annotated[ListRolesHandler, Depends(get_list_roles_handler)]
ListEmployeesHandlerDep = Annotated[ListEmployeesHandler, Depends(get_list_employees_handler)]
ListManagersHandlerDep = Annotated[ListManagersHandler, Depends(get_list_managers_handler)]
GetEmployeeHandlerDep = Annotated[GetEmployeeHandler, Depends(get_get_employee_handler)]
CreateEmployeeHandlerDep = Annotated[CreateEmployeeHandler, Depends(get_create_employee_handler)]
UpdateEmployeeHandlerDep = Annotated[UpdateEmployeeHandler, Depends(get_update_employee_handler)]
SetEmployeeActiveHandlerDep = Annotated[
    SetEmployeeActiveHandler, Depends(get_set_employee_active_handler)
]
ApproveEmployeeHandlerDep = Annotated[ApproveEmployeeHandler, Depends(get_approve_employee_handler)]
RejectEmployeeHandlerDep = Annotated[RejectEmployeeHandler, Depends(get_reject_employee_handler)]
RegisterPunchHandlerDep = Annotated[RegisterPunchHandler, Depends(get_register_punch_handler)]
GetTodayPunchesHandlerDep = Annotated[
    GetTodayPunchesHandler, Depends(get_get_today_punches_handler)
]
GetMyScheduleHandlerDep = Annotated[GetMyScheduleHandler, Depends(get_get_my_schedule_handler)]
GetScheduleHistoryHandlerDep = Annotated[
    GetScheduleHistoryHandler, Depends(get_get_schedule_history_handler)
]
GetEmployeeScheduleHandlerDep = Annotated[
    GetEmployeeScheduleHandler, Depends(get_get_employee_schedule_handler)
]
ListSchedulesHandlerDep = Annotated[ListSchedulesHandler, Depends(get_list_schedules_handler)]
UpsertScheduleHandlerDep = Annotated[UpsertScheduleHandler, Depends(get_upsert_schedule_handler)]


def get_get_my_timesheet_handler(timesheets: TimesheetServiceDep) -> GetMyTimesheetHandler:
    return GetMyTimesheetHandler(timesheets)


def get_get_employee_timesheet_handler(
    timesheets: TimesheetServiceDep,
    team: TeamAccessDep,
) -> GetEmployeeTimesheetHandler:
    return GetEmployeeTimesheetHandler(timesheets, team)


GetMyTimesheetHandlerDep = Annotated[GetMyTimesheetHandler, Depends(get_get_my_timesheet_handler)]
GetEmployeeTimesheetHandlerDep = Annotated[
    GetEmployeeTimesheetHandler, Depends(get_get_employee_timesheet_handler)
]


def get_hour_bank_entry_repository(session: SessionDep) -> HourBankEntryRepository:
    return SqlAlchemyHourBankEntryRepository(session)


HourBankEntryRepositoryDep = Annotated[
    HourBankEntryRepository, Depends(get_hour_bank_entry_repository)
]


def get_get_hour_bank_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    entries: HourBankEntryRepositoryDep,
    timesheets: TimesheetServiceDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    closed_balances: ClosedBalanceReaderDep,
    team: TeamAccessDep,
) -> GetHourBankHandler:
    return GetHourBankHandler(
        users, punches, entries, timesheets, clock, time_zone, closed_balances, team=team
    )


def get_create_hour_bank_entry_handler(
    users: UserRepositoryDep,
    entries: HourBankEntryRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    notifications: NotificationPublisherDep,
) -> CreateHourBankEntryHandler:
    return CreateHourBankEntryHandler(
        users, entries, clock, time_zone, unit_of_work, month_lock, audit, notifications
    )


GetHourBankHandlerDep = Annotated[GetHourBankHandler, Depends(get_get_hour_bank_handler)]
CreateHourBankEntryHandlerDep = Annotated[
    CreateHourBankEntryHandler, Depends(get_create_hour_bank_entry_handler)
]


def get_adjustment_repository(session: SessionDep) -> AdjustmentRepository:
    return SqlAlchemyAdjustmentRepository(session)


AdjustmentRepositoryDep = Annotated[AdjustmentRepository, Depends(get_adjustment_repository)]


def get_create_adjustment_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    settings: SettingsDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    users: UserRepositoryDep,
    notifications: NotificationPublisherDep,
) -> CreateAdjustmentHandler:
    return CreateAdjustmentHandler(
        adjustments,
        punches,
        clock,
        time_zone,
        settings.adjustment_window_days,
        unit_of_work,
        month_lock,
        audit,
        users,
        notifications,
    )


def get_cancel_adjustment_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> CancelAdjustmentHandler:
    return CancelAdjustmentHandler(adjustments, punches, clock, unit_of_work, audit)


def get_list_my_adjustments_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    users: UserRepositoryDep,
) -> ListMyAdjustmentsHandler:
    return ListMyAdjustmentsHandler(adjustments, punches, users)


def get_get_my_adjustment_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    users: UserRepositoryDep,
) -> GetMyAdjustmentHandler:
    return GetMyAdjustmentHandler(adjustments, punches, users)


def get_punch_corrector(session: SessionDep) -> PunchCorrector:
    return SqlAlchemyPunchCorrector(session)


PunchCorrectorDep = Annotated[PunchCorrector, Depends(get_punch_corrector)]


def get_approve_adjustment_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    corrector: PunchCorrectorDep,
    users: UserRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    team: TeamAccessDep,
    notifications: NotificationPublisherDep,
) -> ApproveAdjustmentHandler:
    return ApproveAdjustmentHandler(
        adjustments,
        punches,
        corrector,
        users,
        clock,
        unit_of_work,
        month_lock,
        audit,
        team,
        notifications,
    )


def get_reject_adjustment_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    users: UserRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    team: TeamAccessDep,
    notifications: NotificationPublisherDep,
) -> RejectAdjustmentHandler:
    return RejectAdjustmentHandler(
        adjustments, punches, users, clock, unit_of_work, month_lock, audit, team, notifications
    )


def get_list_all_adjustments_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    users: UserRepositoryDep,
    team: TeamAccessDep,
) -> ListAllAdjustmentsHandler:
    return ListAllAdjustmentsHandler(adjustments, punches, users, team)


def get_get_adjustment_detail_handler(
    adjustments: AdjustmentRepositoryDep,
    punches: PunchRepositoryDep,
    users: UserRepositoryDep,
    team: TeamAccessDep,
) -> GetAdjustmentDetailHandler:
    return GetAdjustmentDetailHandler(adjustments, punches, users, team)


def get_get_pending_count_handler(
    adjustments: AdjustmentRepositoryDep, team: TeamAccessDep
) -> GetPendingCountHandler:
    return GetPendingCountHandler(adjustments, team)


CreateAdjustmentHandlerDep = Annotated[
    CreateAdjustmentHandler, Depends(get_create_adjustment_handler)
]
CancelAdjustmentHandlerDep = Annotated[
    CancelAdjustmentHandler, Depends(get_cancel_adjustment_handler)
]
ListMyAdjustmentsHandlerDep = Annotated[
    ListMyAdjustmentsHandler, Depends(get_list_my_adjustments_handler)
]
GetMyAdjustmentHandlerDep = Annotated[
    GetMyAdjustmentHandler, Depends(get_get_my_adjustment_handler)
]
ApproveAdjustmentHandlerDep = Annotated[
    ApproveAdjustmentHandler, Depends(get_approve_adjustment_handler)
]
RejectAdjustmentHandlerDep = Annotated[
    RejectAdjustmentHandler, Depends(get_reject_adjustment_handler)
]
ListAllAdjustmentsHandlerDep = Annotated[
    ListAllAdjustmentsHandler, Depends(get_list_all_adjustments_handler)
]
GetAdjustmentDetailHandlerDep = Annotated[
    GetAdjustmentDetailHandler, Depends(get_get_adjustment_detail_handler)
]
GetPendingCountHandlerDep = Annotated[
    GetPendingCountHandler, Depends(get_get_pending_count_handler)
]


def get_create_absence_handler(
    users: UserRepositoryDep,
    absences: AbsenceRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    notifications: NotificationPublisherDep,
) -> CreateAbsenceHandler:
    return CreateAbsenceHandler(
        users, absences, clock, time_zone, unit_of_work, month_lock, audit, notifications
    )


def get_delete_absence_handler(
    absences: AbsenceRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
    notifications: NotificationPublisherDep,
) -> DeleteAbsenceHandler:
    return DeleteAbsenceHandler(absences, unit_of_work, month_lock, audit, notifications)


def get_list_absences_handler(
    absences: AbsenceRepositoryDep,
    users: UserRepositoryDep,
) -> ListAbsencesHandler:
    return ListAbsencesHandler(absences, users)


def get_list_my_absences_handler(
    absences: AbsenceRepositoryDep,
    users: UserRepositoryDep,
) -> ListMyAbsencesHandler:
    return ListMyAbsencesHandler(absences, users)


CreateAbsenceHandlerDep = Annotated[CreateAbsenceHandler, Depends(get_create_absence_handler)]
DeleteAbsenceHandlerDep = Annotated[DeleteAbsenceHandler, Depends(get_delete_absence_handler)]
ListAbsencesHandlerDep = Annotated[ListAbsencesHandler, Depends(get_list_absences_handler)]
ListMyAbsencesHandlerDep = Annotated[ListMyAbsencesHandler, Depends(get_list_my_absences_handler)]


def get_create_holiday_handler(
    holidays: HolidayRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
) -> CreateHolidayHandler:
    return CreateHolidayHandler(holidays, clock, unit_of_work, month_lock, audit)


def get_delete_holiday_handler(
    holidays: HolidayRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
) -> DeleteHolidayHandler:
    return DeleteHolidayHandler(holidays, unit_of_work, month_lock, audit)


def get_import_national_holidays_handler(
    holidays: HolidayRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    month_lock: MonthLockDep,
    audit: AuditLoggerDep,
) -> ImportNationalHolidaysHandler:
    return ImportNationalHolidaysHandler(holidays, clock, unit_of_work, month_lock, audit)


def get_list_holidays_handler(
    holidays: HolidayRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> ListHolidaysHandler:
    return ListHolidaysHandler(holidays, clock, time_zone)


CreateHolidayHandlerDep = Annotated[CreateHolidayHandler, Depends(get_create_holiday_handler)]
DeleteHolidayHandlerDep = Annotated[DeleteHolidayHandler, Depends(get_delete_holiday_handler)]
ImportNationalHolidaysHandlerDep = Annotated[
    ImportNationalHolidaysHandler, Depends(get_import_national_holidays_handler)
]
ListHolidaysHandlerDep = Annotated[ListHolidaysHandler, Depends(get_list_holidays_handler)]


def get_closure_repository(session: SessionDep) -> ClosureRepository:
    return SqlAlchemyClosureRepository(session)


ClosureRepositoryDep = Annotated[ClosureRepository, Depends(get_closure_repository)]


def get_snapshot_builder(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    timesheets: TimesheetServiceDep,
) -> SnapshotBuilder:
    return SnapshotBuilder(users, punches, timesheets)


SnapshotBuilderDep = Annotated[SnapshotBuilder, Depends(get_snapshot_builder)]


def get_list_closures_handler(
    closures: ClosureRepositoryDep,
    users: UserRepositoryDep,
) -> ListClosuresHandler:
    return ListClosuresHandler(closures, users)


def get_get_closure_handler(
    closures: ClosureRepositoryDep,
    users: UserRepositoryDep,
) -> GetClosureHandler:
    return GetClosureHandler(closures, users)


def get_preview_closure_handler(
    closures: ClosureRepositoryDep,
    adjustments: AdjustmentRepositoryDep,
    builder: SnapshotBuilderDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> PreviewClosureHandler:
    return PreviewClosureHandler(closures, adjustments, builder, clock, time_zone)


def get_close_month_handler(
    closures: ClosureRepositoryDep,
    adjustments: AdjustmentRepositoryDep,
    users: UserRepositoryDep,
    builder: SnapshotBuilderDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
    notifications: NotificationPublisherDep,
) -> CloseMonthHandler:
    return CloseMonthHandler(
        closures, adjustments, users, builder, clock, time_zone, unit_of_work, audit, notifications
    )


def get_reopen_month_handler(
    closures: ClosureRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> ReopenMonthHandler:
    return ReopenMonthHandler(closures, unit_of_work, audit)


ListClosuresHandlerDep = Annotated[ListClosuresHandler, Depends(get_list_closures_handler)]
GetClosureHandlerDep = Annotated[GetClosureHandler, Depends(get_get_closure_handler)]
PreviewClosureHandlerDep = Annotated[PreviewClosureHandler, Depends(get_preview_closure_handler)]
CloseMonthHandlerDep = Annotated[CloseMonthHandler, Depends(get_close_month_handler)]
ReopenMonthHandlerDep = Annotated[ReopenMonthHandler, Depends(get_reopen_month_handler)]


def get_list_audit_logs_handler(
    logs: AuditLogRepositoryDep, time_zone: WorkTimeZoneDep
) -> ListAuditLogsHandler:
    return ListAuditLogsHandler(logs, time_zone)


def get_list_audit_actions_handler() -> ListAuditActionsHandler:
    return ListAuditActionsHandler()


ListAuditLogsHandlerDep = Annotated[ListAuditLogsHandler, Depends(get_list_audit_logs_handler)]
ListAuditActionsHandlerDep = Annotated[
    ListAuditActionsHandler, Depends(get_list_audit_actions_handler)
]


def get_hour_bank_calculator(
    entries: HourBankEntryRepositoryDep,
    timesheets: TimesheetServiceDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    closed_balances: ClosedBalanceReaderDep,
) -> HourBankCalculator:
    return HourBankCalculator(entries, timesheets, clock, time_zone, closed_balances)


HourBankCalculatorDep = Annotated[HourBankCalculator, Depends(get_hour_bank_calculator)]


def get_report_filters_handler(
    users: UserRepositoryDep, team: TeamAccessDep
) -> ReportFiltersHandler:
    return ReportFiltersHandler(users, team)


def get_monthly_summary_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    timesheets: TimesheetServiceDep,
    closed_months: ClosedMonthReaderDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    team: TeamAccessDep,
) -> MonthlySummaryHandler:
    return MonthlySummaryHandler(users, punches, timesheets, closed_months, clock, time_zone, team)


def get_occurrences_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    timesheets: TimesheetServiceDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    team: TeamAccessDep,
) -> OccurrencesHandler:
    return OccurrencesHandler(users, punches, timesheets, clock, time_zone, team)


def get_balances_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    hour_bank: HourBankCalculatorDep,
    team: TeamAccessDep,
) -> BalancesHandler:
    return BalancesHandler(users, punches, hour_bank, team)


ReportFiltersHandlerDep = Annotated[ReportFiltersHandler, Depends(get_report_filters_handler)]
MonthlySummaryHandlerDep = Annotated[MonthlySummaryHandler, Depends(get_monthly_summary_handler)]
OccurrencesHandlerDep = Annotated[OccurrencesHandler, Depends(get_occurrences_handler)]
BalancesHandlerDep = Annotated[BalancesHandler, Depends(get_balances_handler)]


def get_writer_selector() -> WriterSelector:
    return DocumentWriterSelector()


WriterSelectorDep = Annotated[WriterSelector, Depends(get_writer_selector)]


def get_export_finisher(
    writers: WriterSelectorDep,
    audit: AuditLoggerDep,
    unit_of_work: UnitOfWorkDep,
) -> ExportFinisher:
    return ExportFinisher(writers, audit, unit_of_work)


ExportFinisherDep = Annotated[ExportFinisher, Depends(get_export_finisher)]


def get_export_timesheet_handler(
    timesheets: TimesheetServiceDep,
    users: UserRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    finisher: ExportFinisherDep,
    team: TeamAccessDep,
) -> ExportTimesheetHandler:
    return ExportTimesheetHandler(timesheets, users, clock, time_zone, finisher, team)


def get_export_monthly_summary_handler(
    reports: MonthlySummaryHandlerDep,
    closed_months: ClosedMonthReaderDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    finisher: ExportFinisherDep,
) -> ExportMonthlySummaryHandler:
    return ExportMonthlySummaryHandler(reports, closed_months, clock, time_zone, finisher)


def get_export_occurrences_handler(
    occurrences: OccurrencesHandlerDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    finisher: ExportFinisherDep,
) -> ExportOccurrencesHandler:
    return ExportOccurrencesHandler(occurrences, clock, time_zone, finisher)


def get_export_balances_handler(
    reports: BalancesHandlerDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    finisher: ExportFinisherDep,
) -> ExportBalancesHandler:
    return ExportBalancesHandler(reports, clock, time_zone, finisher)


ExportTimesheetHandlerDep = Annotated[ExportTimesheetHandler, Depends(get_export_timesheet_handler)]
ExportMonthlySummaryHandlerDep = Annotated[
    ExportMonthlySummaryHandler, Depends(get_export_monthly_summary_handler)
]
ExportOccurrencesHandlerDep = Annotated[
    ExportOccurrencesHandler, Depends(get_export_occurrences_handler)
]
ExportBalancesHandlerDep = Annotated[ExportBalancesHandler, Depends(get_export_balances_handler)]


def get_team_today_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    schedules: ScheduleRepositoryDep,
    absences: AbsenceRepositoryDep,
    holidays: HolidayRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    team: TeamAccessDep,
) -> GetTeamTodayHandler:
    return GetTeamTodayHandler(
        users, punches, schedules, absences, holidays, clock, time_zone, team
    )


def get_team_summary_handler(
    users: UserRepositoryDep,
    punches: PunchRepositoryDep,
    timesheets: TimesheetServiceDep,
    adjustments: AdjustmentRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    team: TeamAccessDep,
) -> GetTeamSummaryHandler:
    return GetTeamSummaryHandler(users, punches, timesheets, adjustments, clock, time_zone, team)


GetTeamTodayHandlerDep = Annotated[GetTeamTodayHandler, Depends(get_team_today_handler)]
GetTeamSummaryHandlerDep = Annotated[GetTeamSummaryHandler, Depends(get_team_summary_handler)]


def get_list_my_notifications_handler(
    notifications: NotificationRepositoryDep,
    users: UserRepositoryDep,
    timesheets: TimesheetServiceDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
) -> ListMyNotificationsHandler:
    checker = IncompleteDayChecker(notifications, timesheets, clock, time_zone)
    return ListMyNotificationsHandler(notifications, users, checker, unit_of_work)


def get_get_unread_count_handler(
    notifications: NotificationRepositoryDep,
) -> GetUnreadCountHandler:
    return GetUnreadCountHandler(notifications)


def get_mark_notification_read_handler(
    notifications: NotificationRepositoryDep, clock: ClockDep, unit_of_work: UnitOfWorkDep
) -> MarkNotificationReadHandler:
    return MarkNotificationReadHandler(notifications, clock, unit_of_work)


def get_mark_all_read_handler(
    notifications: NotificationRepositoryDep, clock: ClockDep, unit_of_work: UnitOfWorkDep
) -> MarkAllReadHandler:
    return MarkAllReadHandler(notifications, clock, unit_of_work)


ListMyNotificationsHandlerDep = Annotated[
    ListMyNotificationsHandler, Depends(get_list_my_notifications_handler)
]
GetUnreadCountHandlerDep = Annotated[GetUnreadCountHandler, Depends(get_get_unread_count_handler)]
MarkNotificationReadHandlerDep = Annotated[
    MarkNotificationReadHandler, Depends(get_mark_notification_read_handler)
]
MarkAllReadHandlerDep = Annotated[MarkAllReadHandler, Depends(get_mark_all_read_handler)]


def get_finding_input_reader(
    punches: PunchRepositoryDep,
    schedules: ScheduleRepositoryDep,
    absences: AbsenceRepositoryDep,
    holidays: HolidayRepositoryDep,
    time_zone: WorkTimeZoneDep,
) -> FindingInputReader:
    return SqlFindingInputReader(punches, schedules, absences, holidays, time_zone)


def get_dismissal_repository(session: SessionDep) -> DismissalRepository:
    return SqlAlchemyDismissalRepository(session)


FindingInputReaderDep = Annotated[FindingInputReader, Depends(get_finding_input_reader)]
DismissalRepositoryDep = Annotated[DismissalRepository, Depends(get_dismissal_repository)]


def get_finding_service(
    users: UserRepositoryDep,
    team: TeamAccessDep,
    reader: FindingInputReaderDep,
    dismissals: DismissalRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> FindingService:
    return FindingService(users, team, reader, dismissals, clock, time_zone)


def get_finding_explainer(settings: SettingsDep) -> FindingExplainer:
    return create_explainer(settings)


FindingServiceDep = Annotated[FindingService, Depends(get_finding_service)]
FindingExplainerDep = Annotated[FindingExplainer, Depends(get_finding_explainer)]


def get_list_findings_handler(
    service: FindingServiceDep, settings: SettingsDep
) -> ListFindingsHandler:
    return ListFindingsHandler(service, is_explainer_enabled(settings))


def get_dismiss_finding_handler(
    service: FindingServiceDep,
    dismissals: DismissalRepositoryDep,
    users: UserRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> DismissFindingHandler:
    return DismissFindingHandler(service, dismissals, users, clock, unit_of_work, audit)


def get_restore_finding_handler(
    team: TeamAccessDep,
    dismissals: DismissalRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> RestoreFindingHandler:
    return RestoreFindingHandler(team, dismissals, unit_of_work, audit)


def get_explain_finding_handler(
    service: FindingServiceDep,
    explainer: FindingExplainerDep,
    settings: SettingsDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
    limiter: ExplainLimiterDep,
) -> ExplainFindingHandler:
    return ExplainFindingHandler(
        service, explainer, is_explainer_enabled(settings), unit_of_work, audit, limiter
    )


ListFindingsHandlerDep = Annotated[ListFindingsHandler, Depends(get_list_findings_handler)]
DismissFindingHandlerDep = Annotated[DismissFindingHandler, Depends(get_dismiss_finding_handler)]
RestoreFindingHandlerDep = Annotated[RestoreFindingHandler, Depends(get_restore_finding_handler)]
ExplainFindingHandlerDep = Annotated[ExplainFindingHandler, Depends(get_explain_finding_handler)]


def get_list_work_sites_handler(sites: WorkSiteRepositoryDep) -> ListWorkSitesHandler:
    return ListWorkSitesHandler(sites)


def get_create_work_site_handler(
    sites: WorkSiteRepositoryDep, unit_of_work: UnitOfWorkDep, audit: AuditLoggerDep
) -> CreateWorkSiteHandler:
    return CreateWorkSiteHandler(sites, unit_of_work, audit)


def get_update_work_site_handler(
    sites: WorkSiteRepositoryDep,
    settings: GeolocationSettingsRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> UpdateWorkSiteHandler:
    return UpdateWorkSiteHandler(sites, settings, unit_of_work, audit)


def get_delete_work_site_handler(
    sites: WorkSiteRepositoryDep,
    settings: GeolocationSettingsRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> DeleteWorkSiteHandler:
    return DeleteWorkSiteHandler(sites, settings, unit_of_work, audit)


def get_geolocation_settings_handler(
    settings: GeolocationSettingsRepositoryDep, acknowledgements: AcknowledgementRepositoryDep
) -> GetSettingsHandler:
    return GetSettingsHandler(settings, acknowledgements)


def get_change_mode_handler(
    settings: GeolocationSettingsRepositoryDep,
    sites: WorkSiteRepositoryDep,
    acknowledgements: AcknowledgementRepositoryDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> ChangeModeHandler:
    return ChangeModeHandler(settings, sites, acknowledgements, unit_of_work, audit)


def get_acknowledge_notice_handler(
    acknowledgements: AcknowledgementRepositoryDep,
    clock: ClockDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> AcknowledgeNoticeHandler:
    return AcknowledgeNoticeHandler(acknowledgements, clock, unit_of_work, audit)


def get_purge_locations_handler(
    locations: PunchLocationRepositoryDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
    unit_of_work: UnitOfWorkDep,
    audit: AuditLoggerDep,
) -> PurgeHandler:
    return PurgeHandler(locations, clock, time_zone, unit_of_work, audit)


def get_list_punch_locations_handler(
    locations: PunchLocationRepositoryDep,
    users: UserRepositoryDep,
    team: TeamAccessDep,
    clock: ClockDep,
    time_zone: WorkTimeZoneDep,
) -> ListPunchLocationsHandler:
    return ListPunchLocationsHandler(locations, users, team, clock, time_zone)


ListWorkSitesHandlerDep = Annotated[ListWorkSitesHandler, Depends(get_list_work_sites_handler)]
CreateWorkSiteHandlerDep = Annotated[CreateWorkSiteHandler, Depends(get_create_work_site_handler)]
UpdateWorkSiteHandlerDep = Annotated[UpdateWorkSiteHandler, Depends(get_update_work_site_handler)]
DeleteWorkSiteHandlerDep = Annotated[DeleteWorkSiteHandler, Depends(get_delete_work_site_handler)]
GetGeolocationSettingsHandlerDep = Annotated[
    GetSettingsHandler, Depends(get_geolocation_settings_handler)
]
ChangeModeHandlerDep = Annotated[ChangeModeHandler, Depends(get_change_mode_handler)]
AcknowledgeNoticeHandlerDep = Annotated[
    AcknowledgeNoticeHandler, Depends(get_acknowledge_notice_handler)
]
PurgeLocationsHandlerDep = Annotated[PurgeHandler, Depends(get_purge_locations_handler)]
ListPunchLocationsHandlerDep = Annotated[
    ListPunchLocationsHandler, Depends(get_list_punch_locations_handler)
]


def get_anonymize_employee_handler(
    session: SessionDep, settings: SettingsDep, clock: ClockDep
) -> AnonymizeEmployeeHandler:
    return build_anonymize_employee_handler(session, settings, clock)


AnonymizeEmployeeHandlerDep = Annotated[
    AnonymizeEmployeeHandler, Depends(get_anonymize_employee_handler)
]
