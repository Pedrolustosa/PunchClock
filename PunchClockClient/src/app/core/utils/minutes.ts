export function formatMinutes(total: number): string {
  const minutes = Math.max(0, Math.floor(total));
  const hours = Math.floor(minutes / 60);
  const rest = minutes % 60;
  return `${hours}h ${String(rest).padStart(2, '0')}min`;
}

export function parseWallTime(value: string | null | undefined): number | null {
  const match = /^([01]\d|2[0-3]):([0-5]\d)/.exec(value ?? '');
  return match ? Number(match[1]) * 60 + Number(match[2]) : null;
}
