import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  computed,
  input,
  output,
  signal,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

export const MAX_NOTE_LENGTH = 200;

let nextDialogId = 0;

@Component({
  selector: 'app-dismiss-dialog',
  imports: [TranslatePipe],
  templateUrl: './dismiss-dialog.component.html',
  styleUrl: './dismiss-dialog.component.scss',
  host: { '(document:keydown.escape)': 'cancel()' },
})
export class DismissDialogComponent implements AfterViewInit, OnDestroy {
  readonly description = input.required<string>();
  readonly busy = input(false);
  readonly error = input<string | null>(null);

  readonly confirmed = output<string | null>();
  readonly cancelled = output<void>();

  protected readonly maxLength = MAX_NOTE_LENGTH;
  protected readonly titleId = `dismiss-dialog-title-${nextDialogId}`;
  protected readonly noteId = `dismiss-dialog-note-${nextDialogId++}`;
  protected readonly note = signal('');
  protected readonly remaining = computed(() => MAX_NOTE_LENGTH - this.note().length);

  private readonly noteInput = viewChild.required<ElementRef<HTMLTextAreaElement>>('noteInput');
  private readonly previousFocus =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  ngAfterViewInit(): void {
    this.noteInput().nativeElement.focus();
  }

  ngOnDestroy(): void {
    this.previousFocus?.focus();
  }

  protected onInput(event: Event): void {
    this.note.set((event.target as HTMLTextAreaElement).value.slice(0, MAX_NOTE_LENGTH));
  }

  protected confirm(): void {
    if (!this.busy()) {
      this.confirmed.emit(this.note().trim() || null);
    }
  }

  protected cancel(): void {
    if (!this.busy()) {
      this.cancelled.emit();
    }
  }
}
