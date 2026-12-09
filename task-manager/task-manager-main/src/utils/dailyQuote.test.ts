import { describe, expect, it } from 'vitest';
import { QUOTES } from '../config/quotes';
import { getQuoteOfTheDay } from './dailyQuote';

describe('getQuoteOfTheDay', () => {
  it('같은 날은 하루 중 몇 시든 같은 격언이다', () => {
    const morning = getQuoteOfTheDay(new Date(2026, 11, 9, 0, 0, 1));
    const night = getQuoteOfTheDay(new Date(2026, 11, 9, 23, 59, 59));
    expect(morning).toBe(night);
  });

  it('날이 바뀌면 목록의 다음 격언이 나온다', () => {
    const list = ['a', 'b', 'c'];
    const first = getQuoteOfTheDay(new Date(2026, 11, 9), list);
    const second = getQuoteOfTheDay(new Date(2026, 11, 10), list);
    expect(list.indexOf(second)).toBe((list.indexOf(first) + 1) % list.length);
  });

  it('목록 길이만큼 지나면 처음으로 돌아간다', () => {
    const list = ['a', 'b', 'c'];
    expect(getQuoteOfTheDay(new Date(2026, 11, 9), list)).toBe(getQuoteOfTheDay(new Date(2026, 11, 12), list));
  });

  it('연속된 날 동안 모든 격언을 한 번씩 보여 준다', () => {
    const seen = new Set<string>();
    for (let day = 0; day < QUOTES.length; day++) seen.add(getQuoteOfTheDay(new Date(2026, 0, 1 + day)));
    expect(seen.size).toBe(QUOTES.length);
  });

  it('월말·연말·윤일을 넘겨도 하루에 하나씩 넘어간다', () => {
    const list = ['a', 'b', 'c', 'd', 'e'];
    const days = [new Date(2028, 1, 28), new Date(2028, 1, 29), new Date(2028, 2, 1), new Date(2028, 11, 31), new Date(2029, 0, 1)];
    const indexes = days.map((d) => list.indexOf(getQuoteOfTheDay(d, list)));
    expect(indexes[1]).toBe((indexes[0] + 1) % 5);
    expect(indexes[2]).toBe((indexes[1] + 1) % 5);
    expect(indexes[4]).toBe((indexes[3] + 1) % 5);
  });

  it('고정 목록은 비어 있지 않고 모두 글자가 있다', () => {
    expect(QUOTES.length).toBeGreaterThanOrEqual(30);
    expect(QUOTES.every((q) => q.trim().length > 0)).toBe(true);
    expect(new Set(QUOTES).size).toBe(QUOTES.length);
  });

  it('목록이 비어 있으면 빈 글자를 돌려준다', () => {
    expect(getQuoteOfTheDay(new Date(), [])).toBe('');
  });

  it('인수 없이 불러도 목록 안의 격언이다', () => {
    expect(QUOTES).toContain(getQuoteOfTheDay());
  });
});
