import en from '../../../../public/i18n/en.json';
import pt from '../../../../public/i18n/pt.json';

type Messages = { [key: string]: string | Messages };

const PLACEHOLDER = /\{\{\s*([\w.]+)\s*\}\}/g;

function flatten(messages: Messages, prefix = ''): Map<string, string> {
  const flat = new Map<string, string>();
  for (const [key, value] of Object.entries(messages)) {
    const path = prefix ? `${prefix}.${key}` : key;
    if (typeof value === 'string') {
      flat.set(path, value);
    } else {
      for (const [child, text] of flatten(value, path)) {
        flat.set(child, text);
      }
    }
  }
  return flat;
}

function placeholders(text: string): string[] {
  return [...new Set(Array.from(text.matchAll(PLACEHOLDER), (match) => match[1]))].sort();
}

const PT = flatten(pt as Messages);
const EN = flatten(en as Messages);

describe('i18n parity', () => {
  it('has the same keys in pt and en', () => {
    const missingInEn = [...PT.keys()].filter((key) => !EN.has(key));
    const missingInPt = [...EN.keys()].filter((key) => !PT.has(key));

    expect({ missingInEn, missingInPt }).toEqual({ missingInEn: [], missingInPt: [] });
  });

  it('has no empty text', () => {
    const empty = [...PT, ...EN].filter(([, text]) => !text.trim()).map(([key]) => key);

    expect(empty).toEqual([]);
  });

  it('uses the same placeholders in both languages', () => {
    const mismatched = [...PT]
      .filter(([key]) => EN.has(key))
      .filter(([key, text]) => placeholders(text).join() !== placeholders(EN.get(key) ?? '').join())
      .map(([key, text]) => `${key}: pt ${placeholders(text).join()} / en ${placeholders(EN.get(key) ?? '').join()}`);

    expect(mismatched).toEqual([]);
  });
});
