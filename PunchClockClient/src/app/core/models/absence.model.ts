export type AbsenceKind = 'Vacation' | 'MedicalCertificate' | 'JustifiedAbsence' | 'Compensation';

export const ABSENCE_KINDS: readonly AbsenceKind[] = [
  'Vacation',
  'MedicalCertificate',
  'JustifiedAbsence',
  'Compensation',
];

export const ABSENCE_KIND_CLASSES: Record<AbsenceKind, string> = {
  Vacation: 'bg-sky-50 text-sky-700 ring-sky-300',
  MedicalCertificate: 'bg-violet-50 text-violet-700 ring-violet-300',
  JustifiedAbsence: 'bg-emerald-50 text-emerald-700 ring-emerald-300',
  Compensation: 'bg-amber-50 text-amber-800 ring-amber-300',
};

export const MAX_ABSENCE_DAYS = 60;

export const MAX_ABSENCE_NOTE_LENGTH = 200;

export interface AbsenceEmployee {
  id: string;
  fullName: string;
  email: string;
}

export interface Absence {
  id: string;
  userId: string;
  kind: AbsenceKind;
  startDate: string;
  endDate: string;
  totalDays: number;
  note: string | null;
  createdAt: string;
  employee: AbsenceEmployee;
}

export interface PagedAbsences {
  items: Absence[];
  page: number;
  pageSize: number;
  totalItems: number;
  totalPages: number;
}

export interface AbsenceListParams {
  kind: AbsenceKind | null;
  dateFrom: string | null;
  dateTo: string | null;
  search: string;
  page: number;
  pageSize: number;
}

export interface CreateAbsencePayload {
  userId: string;
  kind: AbsenceKind;
  startDate: string;
  endDate: string;
  note: string | null;
}

export interface DayAbsence {
  id: string;
  kind: AbsenceKind;
}
