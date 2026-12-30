import { COMPANY_ROLES, EMPLOYEE_ROLES, LEADER_ROLES, REVIEWER_ROLES, hasAnyRole } from './user.model';

describe('role groups', () => {
  it('gives company-wide scope to Admin and HR only', () => {
    expect(hasAnyRole({ roles: ['HR', 'Employee'] }, COMPANY_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['Admin'] }, COMPANY_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['Manager', 'Employee'] }, COMPANY_ROLES)).toBe(false);
  });

  it('lets Admin, HR, senior managers and managers review', () => {
    expect(hasAnyRole({ roles: ['Manager'] }, REVIEWER_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['SeniorManager'] }, REVIEWER_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['HR'] }, REVIEWER_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['Employee'] }, REVIEWER_ROLES)).toBe(false);
  });

  it('treats senior managers and managers as team leaders without company scope', () => {
    expect(hasAnyRole({ roles: ['SeniorManager', 'Employee'] }, LEADER_ROLES)).toBe(true);
    expect(hasAnyRole({ roles: ['SeniorManager', 'Employee'] }, COMPANY_ROLES)).toBe(false);
    expect(hasAnyRole({ roles: ['HR'] }, LEADER_ROLES)).toBe(false);
    expect(EMPLOYEE_ROLES).toContain('SeniorManager');
  });

  it('treats a missing user as having no role', () => {
    expect(hasAnyRole(null, COMPANY_ROLES)).toBe(false);
  });
});
