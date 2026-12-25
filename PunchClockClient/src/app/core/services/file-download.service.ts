import { DOCUMENT } from '@angular/common';
import { HttpClient, HttpErrorResponse, HttpParams, HttpResponse } from '@angular/common/http';
import { Injectable, inject } from '@angular/core';
import { Observable, catchError, from, map, switchMap, throwError } from 'rxjs';
import { environment } from '../../../environments/environment';

type DownloadValue = string | number | boolean | null | undefined;

export type DownloadParams = Record<string, DownloadValue | readonly DownloadValue[]>;

const FALLBACK_FILE_NAME = 'export';
const ENCODED_NAME_PATTERN = /filename\*\s*=\s*(?:UTF-8)?''([^;]+)/i;
const PLAIN_NAME_PATTERN = /filename\s*=\s*"?([^";]+)"?/i;

export function fileNameFrom(header: string | null): string {
  if (!header) {
    return FALLBACK_FILE_NAME;
  }
  const encoded = ENCODED_NAME_PATTERN.exec(header);
  if (encoded) {
    try {
      return decodeURIComponent(encoded[1].trim().replace(/^"|"$/g, ''));
    } catch {
      return FALLBACK_FILE_NAME;
    }
  }
  return PLAIN_NAME_PATTERN.exec(header)?.[1]?.trim() || FALLBACK_FILE_NAME;
}

function isPresent(value: DownloadValue): value is string | number | boolean {
  return value !== null && value !== undefined && value !== '';
}

function toHttpParams(params: DownloadParams): HttpParams {
  let query = new HttpParams();
  for (const [key, value] of Object.entries(params)) {
    if (Array.isArray(value)) {
      for (const item of value.filter(isPresent)) {
        query = query.append(key, String(item));
      }
    } else if (isPresent(value as DownloadValue)) {
      query = query.set(key, String(value));
    }
  }
  return query;
}

async function readBlobError(error: unknown): Promise<unknown> {
  if (!(error instanceof HttpErrorResponse) || !(error.error instanceof Blob)) {
    return error;
  }
  let body: unknown = null;
  try {
    body = JSON.parse(await error.error.text());
  } catch {
    body = null;
  }
  return new HttpErrorResponse({
    error: body,
    headers: error.headers,
    status: error.status,
    statusText: error.statusText,
    url: error.url ?? undefined,
  });
}

@Injectable({ providedIn: 'root' })
export class FileDownloadService {
  private readonly http = inject(HttpClient);
  private readonly document = inject(DOCUMENT);

  download(url: string, params: DownloadParams): Observable<string> {
    return this.http
      .get(`${environment.apiUrl}${url}`, {
        params: toHttpParams(params),
        responseType: 'blob',
        observe: 'response',
      })
      .pipe(
        map((response) => this.save(response)),
        catchError((error: unknown) =>
          from(readBlobError(error)).pipe(switchMap((parsed) => throwError(() => parsed))),
        ),
      );
  }

  private save(response: HttpResponse<Blob>): string {
    const fileName = fileNameFrom(response.headers.get('Content-Disposition'));
    const objectUrl = URL.createObjectURL(response.body ?? new Blob());
    const link = this.document.createElement('a');
    link.href = objectUrl;
    link.download = fileName;
    link.style.display = 'none';
    this.document.body.appendChild(link);
    try {
      link.click();
    } finally {
      link.remove();
      setTimeout(() => URL.revokeObjectURL(objectUrl));
    }
    return fileName;
  }
}
