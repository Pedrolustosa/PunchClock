import {
  AfterViewInit,
  Component,
  ElementRef,
  OnDestroy,
  input,
  output,
  viewChild,
} from '@angular/core';
import { TranslatePipe } from '@ngx-translate/core';

let nextDialogId = 0;

@Component({
  selector: 'app-location-notice-dialog',
  imports: [TranslatePipe],
  templateUrl: './location-notice-dialog.component.html',
  styleUrl: './location-notice-dialog.component.scss',
  host: { '(document:keydown.escape)': 'cancel()' },
})
export class LocationNoticeDialogComponent implements AfterViewInit, OnDestroy {
  readonly busy = input(false);
  readonly error = input<string | null>(null);

  readonly accepted = output<void>();
  readonly cancelled = output<void>();

  protected readonly titleId = `location-notice-title-${nextDialogId}`;
  protected readonly bodyId = `location-notice-body-${nextDialogId++}`;

  private readonly acceptButton = viewChild.required<ElementRef<HTMLButtonElement>>('acceptButton');
  private readonly previousFocus =
    document.activeElement instanceof HTMLElement ? document.activeElement : null;

  ngAfterViewInit(): void {
    this.acceptButton().nativeElement.focus();
  }

  ngOnDestroy(): void {
    this.previousFocus?.focus();
  }

  protected accept(): void {
    if (!this.busy()) {
      this.accepted.emit();
    }
  }

  protected cancel(): void {
    if (!this.busy()) {
      this.cancelled.emit();
    }
  }
}
