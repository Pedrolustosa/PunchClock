import { formatMinutes, parseWallTime } from './minutes';

describe('formatMinutes', () => {
  it.each([
    [0, '0h 00min'],
    [5, '0h 05min'],
    [60, '1h 00min'],
    [90, '1h 30min'],
    [605, '10h 05min'],
    [1439.9, '23h 59min'],
    [-30, '0h 00min'],
  ])('formats %d minutes as %s', (minutes, expected) => {
    expect(formatMinutes(minutes)).toBe(expected);
  });
});

describe('parseWallTime', () => {
  it.each([
    ['08:00', 480],
    ['23:59:59', 1439],
    ['00:00', 0],
  ])('reads %s as %d minutes', (value, expected) => {
    expect(parseWallTime(value)).toBe(expected);
  });

  it.each(['24:00', '8:00', '', null, undefined])('refuses %j', (value) => {
    expect(parseWallTime(value)).toBeNull();
  });
});
