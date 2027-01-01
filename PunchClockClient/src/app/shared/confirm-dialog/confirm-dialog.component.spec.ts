import { ComponentFixture, TestBed } from '@angular/core/testing';
import { ConfirmDialogComponent } from './confirm-dialog.component';

interface Rendered {
  fixture: ComponentFixture<ConfirmDialogComponent>;
  confirmed: ReturnType<typeof vi.fn>;
  cancelled: ReturnType<typeof vi.fn>;
}

function render(busy = false): Rendered {
  TestBed.configureTestingModule({ imports: [ConfirmDialogComponent] });
  const fixture = TestBed.createComponent(ConfirmDialogComponent);
  fixture.componentRef.setInput('title', 'Excluir feriado');
  fixture.componentRef.setInput('message', 'Esta ação não pode ser desfeita.');
  fixture.componentRef.setInput('confirmLabel', 'Excluir');
  fixture.componentRef.setInput('cancelLabel', 'Cancelar');
  fixture.componentRef.setInput('busy', busy);
  const confirmed = vi.fn();
  const cancelled = vi.fn();
  fixture.componentInstance.confirmed.subscribe(confirmed);
  fixture.componentInstance.cancelled.subscribe(cancelled);
  fixture.detectChanges();
  return { fixture, confirmed, cancelled };
}

function button(fixture: ComponentFixture<ConfirmDialogComponent>, label: string): HTMLButtonElement {
  const found = Array.from(
    (fixture.nativeElement as HTMLElement).querySelectorAll<HTMLButtonElement>('button'),
  ).find((item) => item.textContent?.trim() === label);
  if (!found) {
    throw new Error(`No button ${label}`);
  }
  return found;
}

describe('ConfirmDialogComponent', () => {
  it('shows the title and message as an accessible dialog', () => {
    const { fixture } = render();
    const dialog = (fixture.nativeElement as HTMLElement).querySelector('[role="dialog"]');

    expect(dialog?.getAttribute('aria-modal')).toBe('true');
    expect(dialog?.textContent).toContain('Excluir feriado');
    expect(dialog?.textContent).toContain('Esta ação não pode ser desfeita.');
    expect(document.activeElement).toBe(button(fixture, 'Excluir'));
  });

  it('emits confirmed when the confirm button is clicked', () => {
    const { fixture, confirmed, cancelled } = render();

    button(fixture, 'Excluir').click();

    expect(confirmed).toHaveBeenCalledTimes(1);
    expect(cancelled).not.toHaveBeenCalled();
  });

  it('emits cancelled from the cancel button, the backdrop and Escape', () => {
    const { fixture, confirmed, cancelled } = render();

    button(fixture, 'Cancelar').click();
    (fixture.nativeElement as HTMLElement).querySelector<HTMLElement>('[aria-hidden="true"]')?.click();
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));

    expect(cancelled).toHaveBeenCalledTimes(3);
    expect(confirmed).not.toHaveBeenCalled();
  });

  it('ignores both actions while busy', () => {
    const { fixture, confirmed, cancelled } = render(true);

    expect(button(fixture, 'Excluir').disabled).toBe(true);
    expect(button(fixture, 'Cancelar').disabled).toBe(true);
    document.dispatchEvent(new KeyboardEvent('keydown', { key: 'Escape' }));

    expect(confirmed).not.toHaveBeenCalled();
    expect(cancelled).not.toHaveBeenCalled();
  });
});
