export type EntryKind = 'Credit' | 'Debit';

export const ENTRY_KINDS: readonly EntryKind[] = ['Credit', 'Debit'];

export interface MonthBalance {
  month: string;
  calculatedSeconds: number;
  adjustmentsSeconds: number;
  balanceSeconds: number;
  cumulativeSeconds: number;
  isClosed: boolean;
}

export interface HourBankEntry {
  id: string;
  workDate: string;
  kind: EntryKind;
  minutes: number;
  signedSeconds: number;
  reason: string;
  createdBy: string;
  createdByName: string | null;
  createdAt: string;
}

export interface HourBank {
  userId: string;
  fullName: string;
  timeZone: string;
  since: string | null;
  balanceSeconds: number;
  calculatedSeconds: number;
  adjustmentsSeconds: number;
  months: MonthBalance[];
  entries: HourBankEntry[];
}

export interface CreateHourBankEntryPayload {
  kind: EntryKind;
  minutes: number;
  workDate: string;
  reason: string;
}
