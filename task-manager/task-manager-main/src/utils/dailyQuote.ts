import { QUOTES } from '../config/quotes';

// 로컬 날짜가 같으면 같은 격언, 하루 지나면 다음 격언 (목록 끝에 닿으면 처음으로 돌아간다)
export function getQuoteOfTheDay(date: Date = new Date(), quotes: string[] = QUOTES): string {
  if (quotes.length === 0) return '';
  // 시간대·일광절약 영향을 피하려고 로컬 연·월·일을 UTC 날짜로 바꿔 하루 단위 번호를 만든다
  const dayNumber = Math.floor(Date.UTC(date.getFullYear(), date.getMonth(), date.getDate()) / 86_400_000);
  const index = ((dayNumber % quotes.length) + quotes.length) % quotes.length;
  return quotes[index];
}
