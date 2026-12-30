import { HttpErrorResponse } from '@angular/common/http';
import { TranslateService } from '@ngx-translate/core';
import { resolveHttpErrorMessage } from './http-error';

const translate = { instant: (key: string) => key } as unknown as TranslateService;

describe('resolveHttpErrorMessage', () => {
  it('explains rate limiting instead of a generic failure', () => {
    const error = new HttpErrorResponse({ status: 429 });

    expect(resolveHttpErrorMessage(error, translate)).toBe('errors.http.429');
  });

  it('falls back to the generic message for unknown statuses', () => {
    expect(resolveHttpErrorMessage(new HttpErrorResponse({ status: 502 }), translate)).toBe(
      'errors.http.generic',
    );
  });
});
