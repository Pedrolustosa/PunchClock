import { Component, ElementRef, OnDestroy, inject, input, signal, viewChild } from '@angular/core';
import { TranslatePipe, TranslateService } from '@ngx-translate/core';
import { DownloadParams, FileDownloadService } from '../../core/services/file-download.service';
import { LanguageService } from '../../core/services/language.service';
import { resolveHttpErrorMessage } from '../../core/utils/http-error';

export type ExportFormat = 'pdf' | 'xlsx' | 'csv';

interface ExportOption {
  format: ExportFormat;
  label: string;
}

const DONE_VISIBLE_MS = 3000;

let nextMenuId = 0;

@Component({
  selector: 'app-export-menu',
  imports: [TranslatePipe],
  templateUrl: './export-menu.component.html',
  styleUrl: './export-menu.component.scss',
  host: {
    '(document:keydown.escape)': 'closeAndFocus()',
    '(document:click)': 'onDocumentClick($event)',
  },
})
export class ExportMenuComponent implements OnDestroy {
  private readonly downloads = inject(FileDownloadService);
  private readonly languageService = inject(LanguageService);
  private readonly translate = inject(TranslateService);
  private readonly host = inject<ElementRef<HTMLElement>>(ElementRef);

  readonly endpoint = input.required<string>();
  readonly params = input.required<DownloadParams>();
  readonly disabled = input(false);

  protected readonly options: readonly ExportOption[] = [
    { format: 'pdf', label: 'export.pdf' },
    { format: 'xlsx', label: 'export.excel' },
    { format: 'csv', label: 'export.csv' },
  ];
  protected readonly menuId = `export-menu-${nextMenuId}`;
  protected readonly buttonId = `export-button-${nextMenuId++}`;
  protected readonly open = signal(false);
  protected readonly busy = signal(false);
  protected readonly error = signal<string | null>(null);
  protected readonly done = signal(false);

  private readonly trigger = viewChild.required<ElementRef<HTMLButtonElement>>('trigger');
  private doneTimer: ReturnType<typeof setTimeout> | null = null;

  ngOnDestroy(): void {
    this.clearDoneTimer();
  }

  protected toggle(): void {
    if (this.open()) {
      this.open.set(false);
      return;
    }
    this.open.set(true);
    setTimeout(() => this.focusItem(0));
  }

  protected closeAndFocus(): void {
    if (this.open()) {
      this.open.set(false);
      this.trigger().nativeElement.focus();
    }
  }

  protected onDocumentClick(event: MouseEvent): void {
    if (this.host.nativeElement.contains(event.target as Node)) {
      return;
    }
    this.open.set(false);
    this.error.set(null);
  }

  protected onMenuKeydown(event: KeyboardEvent): void {
    const items = this.items();
    const current = items.indexOf(document.activeElement as HTMLButtonElement);
    if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
      event.preventDefault();
      const step = event.key === 'ArrowDown' ? 1 : -1;
      this.focusItem((current + step + items.length) % items.length);
    } else if (event.key === 'Home' || event.key === 'End') {
      event.preventDefault();
      this.focusItem(event.key === 'Home' ? 0 : items.length - 1);
    } else if (event.key === 'Tab') {
      this.open.set(false);
    }
  }

  protected choose(format: ExportFormat): void {
    this.open.set(false);
    this.error.set(null);
    this.done.set(false);
    this.clearDoneTimer();
    this.busy.set(true);
    this.downloads
      .download(this.endpoint(), {
        ...this.params(),
        format,
        lang: this.languageService.currentLanguage(),
      })
      .subscribe({
        next: () => {
          this.busy.set(false);
          this.done.set(true);
          this.doneTimer = setTimeout(() => this.done.set(false), DONE_VISIBLE_MS);
        },
        error: (error: unknown) => {
          this.busy.set(false);
          this.error.set(resolveHttpErrorMessage(error, this.translate));
        },
      });
  }

  private items(): HTMLButtonElement[] {
    return Array.from(
      this.host.nativeElement.querySelectorAll<HTMLButtonElement>('[role="menuitem"]'),
    );
  }

  private focusItem(index: number): void {
    this.items()[index]?.focus();
  }

  private clearDoneTimer(): void {
    if (this.doneTimer !== null) {
      clearTimeout(this.doneTimer);
      this.doneTimer = null;
    }
  }
}
