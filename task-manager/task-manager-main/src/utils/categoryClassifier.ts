import type { Task } from '../types';
import { CATEGORY_KEYWORDS } from '../config/categoryKeywords';

// 키워드 기반 자동 카테고리 분류 (순수 함수: 화면·저장소에 의존하지 않는다)

export type KeywordRules = Record<string, string[]>;

export interface Suggestion {
  categoryId: string;
  keyword: string; // 근거가 된 키워드 (가장 긴 것)
}

export interface ReclassifyChange {
  taskId: string;
  title: string;
  from: string;
  to: string;
  keyword: string;
}

const normalize = (text: string): string => text.toLowerCase().replace(/\s+/g, ' ').trim();

const isAsciiWord = (keyword: string): boolean => /^[a-z0-9]+$/.test(keyword);

const escapeRegExp = (text: string): string => text.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

// 키워드가 제목에 들어 있는지: 영문은 단어 경계, 한글은 부분 문자열
const matchesKeyword = (normalizedTitle: string, rawKeyword: string): boolean => {
  const keyword = normalize(rawKeyword);
  if (!keyword) return false;
  if (isAsciiWord(keyword)) {
    return new RegExp(`(^|[^a-z0-9])${escapeRegExp(keyword)}($|[^a-z0-9])`).test(normalizedTitle);
  }
  return normalizedTitle.includes(keyword);
};

/**
 * 제목으로 카테고리를 추천한다. 추천할 근거가 없으면 null.
 * - availableCategoryIds 에 없는 카테고리는 추천하지 않는다(삭제된 카테고리 보호).
 * - 일치한 키워드 개수가 가장 많은 카테고리를 고르고, 같으면 일치한 키워드가 더 긴 쪽, 그래도 같으면 규칙 순서.
 */
export function classifyTitle(
  title: string,
  availableCategoryIds: string[],
  rules: KeywordRules = CATEGORY_KEYWORDS
): Suggestion | null {
  const normalizedTitle = normalize(title ?? '');
  if (!normalizedTitle) return null;

  let best: { categoryId: string; count: number; longest: string } | null = null;

  for (const categoryId of Object.keys(rules)) {
    if (!availableCategoryIds.includes(categoryId)) continue;

    const matched = [...new Set(rules[categoryId].filter((k) => matchesKeyword(normalizedTitle, k)))];
    if (matched.length === 0) continue;

    const longest = matched.reduce((a, b) => (b.length > a.length ? b : a));
    const better =
      best === null ||
      matched.length > best.count ||
      (matched.length === best.count && longest.length > best.longest.length);
    if (better) best = { categoryId, count: matched.length, longest };
  }

  return best ? { categoryId: best.categoryId, keyword: best.longest } : null;
}

/** 새 할 일을 저장할 때: 추천이 있고 선택한 카테고리와 다를 때만 추천을 돌려준다. */
export function suggestForNewTask(
  title: string,
  selectedCategoryId: string,
  availableCategoryIds: string[],
  rules: KeywordRules = CATEGORY_KEYWORDS
): Suggestion | null {
  const suggestion = classifyTitle(title, availableCategoryIds, rules);
  return suggestion && suggestion.categoryId !== selectedCategoryId ? suggestion : null;
}

/** 기존 할 일 전체의 재분류 계획. 추천이 없거나 이미 같은 카테고리면 포함하지 않는다. */
export function planReclassification(
  tasks: Task[],
  availableCategoryIds: string[],
  rules: KeywordRules = CATEGORY_KEYWORDS
): ReclassifyChange[] {
  const changes: ReclassifyChange[] = [];
  for (const task of tasks) {
    const suggestion = classifyTitle(task.title, availableCategoryIds, rules);
    if (suggestion && suggestion.categoryId !== task.categoryId) {
      changes.push({
        taskId: task.id,
        title: task.title,
        from: task.categoryId,
        to: suggestion.categoryId,
        keyword: suggestion.keyword,
      });
    }
  }
  return changes;
}
