export const MONTH_PATTERN = /^\d{4}-(0[1-9]|1[0-2])$/;

export function currentMonth(date: Date = new Date()): string {
  return `${date.getFullYear()}-${String(date.getMonth() + 1).padStart(2, '0')}`;
}

export function shiftMonth(month: string, delta: number): string {
  const [year, monthNumber] = month.split('-').map(Number);
  const shifted = new Date(Date.UTC(year, monthNumber - 1 + delta, 1));
  return `${shifted.getUTCFullYear()}-${String(shifted.getUTCMonth() + 1).padStart(2, '0')}`;
}

export function completedMonths(count: number, today: Date = new Date()): string[] {
  const current = currentMonth(today);
  return Array.from({ length: count }, (_, index) => shiftMonth(current, -(index + 1)));
}

export function isClosableMonth(month: string | null, today: Date = new Date()): boolean {
  return !!month && MONTH_PATTERN.test(month) && month < currentMonth(today);
}

export function monthDate(month: string): Date {
  const [year, monthNumber] = month.split('-').map(Number);
  return new Date(Date.UTC(year, monthNumber - 1, 1));
}
