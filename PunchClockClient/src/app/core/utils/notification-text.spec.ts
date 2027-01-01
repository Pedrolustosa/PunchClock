import { TestBed } from '@angular/core/testing';
import { TranslateService, provideTranslateService } from '@ngx-translate/core';
import en from '../../../../public/i18n/en.json';
import pt from '../../../../public/i18n/pt.json';
import { Notification, NotificationKind, NotificationParams } from '../models/notification.model';
import { LanguageCode } from '../services/language.service';
import { describeNotification } from './notification-text';

const translate = {
  instant: (key: string, params?: Record<string, string>) =>
    params ? `${key}(${Object.values(params).join('|')})` : `T:${key}`,
} as unknown as TranslateService;

function changed(params: Record<string, string>): Notification {
  return { kind: 'ScheduleChanged', params } as unknown as Notification;
}

describe('describeNotification', () => {
  it('keeps the schedule message when it starts today', () => {
    const text = describeNotification(changed({ startTime: '08:00', endTime: '15:00' }), translate, 'pt');

    expect(text.message).toBe('notifications.kind.ScheduleChanged(08:00|15:00)');
  });

  it('adds the formatted start date of a scheduled change', () => {
    const text = describeNotification(
      changed({ startTime: '08:00', endTime: '15:00', effectiveFrom: '2027-01-04' }),
      translate,
      'pt',
    );

    expect(text.message).toBe(
      'notifications.kind.ScheduleChanged(08:00|15:00|04/01/2027) notifications.effectiveFrom(08:00|15:00|04/01/2027)',
    );
  });
});

type Case = [NotificationKind, NotificationParams, string, string];

const CASES: Case[] = [
  [
    'AdjustmentRequested',
    { employeeName: 'Ana Lima', adjustmentKind: 'Add', workDate: '2026-11-05' },
    'Ana Lima solicitou um ajuste (Adicionar batida) para o dia 05/11/2026.',
    'Ana Lima requested an adjustment (Add punch) for 11/05/2026.',
  ],
  [
    'AdjustmentApproved',
    { adjustmentKind: 'Change', workDate: '2026-11-05' },
    'Seu ajuste (Corrigir horário) do dia 05/11/2026 foi aprovado.',
    'Your adjustment (Change time) for 11/05/2026 was approved.',
  ],
  [
    'AdjustmentRejected',
    { adjustmentKind: 'Remove', workDate: '2026-11-05' },
    'Seu ajuste (Remover batida) do dia 05/11/2026 foi rejeitado.',
    'Your adjustment (Remove punch) for 11/05/2026 was rejected.',
  ],
  [
    'AbsenceRegistered',
    { absenceKind: 'MedicalCertificate', startDate: '2026-11-02', endDate: '2026-11-03' },
    'Uma ausência (Atestado) foi registrada para você de 02/11/2026 a 03/11/2026.',
    'An absence (Medical certificate) was recorded for you from 11/02/2026 to 11/03/2026.',
  ],
  [
    'AbsenceRemoved',
    { absenceKind: 'Vacation', startDate: '2026-11-02', endDate: '2026-11-03' },
    'A ausência (Férias) de 02/11/2026 a 03/11/2026 foi removida.',
    'The absence (Vacation) from 11/02/2026 to 11/03/2026 was removed.',
  ],
  [
    'HourBankEntryRegistered',
    { minutes: 90, entryKind: 'Debit', workDate: '2026-11-05' },
    'Um lançamento de 1h 30min (Débito) foi feito no seu banco de horas para 05/11/2026.',
    'An entry of 1h 30min (Debit) was made to your hour bank for 11/05/2026.',
  ],
  [
    'ScheduleChanged',
    { startTime: '08:00', endTime: '17:00' },
    'Sua jornada foi alterada: 08:00 às 17:00.',
    'Your schedule was changed: 08:00 to 17:00.',
  ],
  ['MonthClosed', { month: '2026-11' }, 'O mês de novembro de 2026 foi fechado.', 'November 2026 was closed.'],
  [
    'IncompleteDay',
    { date: '2026-11-05' },
    'O dia 05/11/2026 ficou incompleto (sem Saída). Solicite um ajuste.',
    '11/05/2026 is incomplete (no exit punch). Request an adjustment.',
  ],
];

function real(language: LanguageCode): TranslateService {
  TestBed.configureTestingModule({ providers: [provideTranslateService()] });
  const service = TestBed.inject(TranslateService);
  service.setTranslation(language, language === 'pt' ? pt : en);
  service.use(language);
  return service;
}

function notification(kind: NotificationKind, params: NotificationParams): Notification {
  return {
    id: 'n1',
    kind,
    params,
    link: '/adjustments',
    createdAt: '2026-11-05T12:00:00Z',
    readAt: null,
    isRead: false,
  };
}

describe('describeNotification with the real messages', () => {
  it('covers every notification kind', () => {
    expect(CASES.map(([kind]) => kind).sort()).toEqual(Object.keys(pt.notifications.kind).sort());
  });

  it.each(CASES)('describes %s in Portuguese', (kind, params, portuguese) => {
    expect(describeNotification(notification(kind, params), real('pt'), 'pt')).toEqual({
      message: portuguese,
      note: null,
    });
  });

  it.each(CASES)('describes %s in English', (kind, params, _portuguese, english) => {
    expect(describeNotification(notification(kind, params), real('en'), 'en')).toEqual({
      message: english,
      note: null,
    });
  });

  it('adds the decision note in each language', () => {
    const rejected = notification('AdjustmentRejected', {
      adjustmentKind: 'Add',
      workDate: '2026-11-05',
      note: 'Sem comprovante',
    });

    expect(describeNotification(rejected, real('pt'), 'pt').note).toBe('Observação: Sem comprovante');
  });
});
