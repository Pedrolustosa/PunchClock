import { Provider, signal } from '@angular/core';
import { WorkTimeZoneService } from '../app/core/services/work-time-zone.service';

export const RECIFE = 'America/Recife';

export function useWorkTimeZone(timeZone: string = RECIFE): Provider {
  const state = signal(timeZone);
  return {
    provide: WorkTimeZoneService,
    useValue: {
      timeZone: state.asReadonly(),
      resolve: (override?: string | null) => override || state(),
      load: () => undefined,
      reset: () => undefined,
      set: (value: string | null | undefined) => {
        if (value) {
          state.set(value);
        }
      },
    },
  };
}
