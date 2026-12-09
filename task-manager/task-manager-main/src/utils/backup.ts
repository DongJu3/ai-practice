import type { AppSettings, AppState, Category, Priority, RecurrenceType, SubTask, Task } from '../types';

// 백업(JSON) 파일 검증·변환. 순수 함수라 저장소를 건드리기 전에 호출할 수 있다.
// 내보내기 파일에서 날짜는 문자열(ISO)이 되므로, 검증하면서 Date 로 되돌린다.

export class BackupError extends Error {
  constructor(message: string) {
    super(message);
    this.name = 'BackupError';
  }
}

export const MAX_BACKUP_CHARS = 20_000_000;
const MAX_TASKS = 20_000;
const MAX_CATEGORIES = 500;
const MAX_TITLE = 1000;
const MAX_DESCRIPTION = 20_000;

const PRIORITIES: Priority[] = ['high', 'medium', 'low'];
const RECURRENCES: RecurrenceType[] = ['none', 'daily', 'weekly', 'monthly', 'custom'];
const THEMES: AppSettings['theme'][] = ['light', 'dark', 'system'];

const DEFAULT_SETTINGS: AppSettings = { theme: 'system', dateFormat: 'yyyy-MM-dd', defaultPriority: 'medium' };

const isRecord = (value: unknown): value is Record<string, unknown> =>
  typeof value === 'object' && value !== null && !Array.isArray(value);

const fail = (message: string): never => {
  throw new BackupError(message);
};

function readString(obj: Record<string, unknown>, key: string, where: string, maxLength: number, required = true): string {
  const value = obj[key];
  if (value === undefined && !required) return '';
  if (typeof value !== 'string') return fail(`${where}의 '${key}' 값이 글자가 아니에요.`);
  if (required && value.trim() === '') return fail(`${where}의 '${key}' 값이 비어 있어요.`);
  if (value.length > maxLength) return fail(`${where}의 '${key}' 값이 너무 길어요.`);
  return value;
}

function readDate(value: unknown, key: string, where: string): Date {
  if (typeof value !== 'string' && typeof value !== 'number') return fail(`${where}의 '${key}' 날짜가 올바르지 않아요.`);
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) return fail(`${where}의 '${key}' 날짜가 올바르지 않아요.`);
  return date;
}

function readOptionalDate(obj: Record<string, unknown>, key: string, where: string): Date | undefined {
  const value = obj[key];
  return value === undefined || value === null ? undefined : readDate(value, key, where);
}

function parseCategory(raw: unknown, index: number): Category {
  const where = `카테고리 ${index + 1}번`;
  if (!isRecord(raw)) return fail(`${where} 항목이 올바르지 않아요.`);
  return {
    id: readString(raw, 'id', where, 200),
    name: readString(raw, 'name', where, 100),
    color: readString(raw, 'color', where, 50),
    createdAt: readDate(raw.createdAt, 'createdAt', where),
  };
}

function parseSubTasks(raw: unknown, where: string): SubTask[] {
  if (raw === undefined) return [];
  if (!Array.isArray(raw)) return fail(`${where}의 체크리스트 형식이 올바르지 않아요.`);
  return raw.map((item, i) => {
    const sub = `${where}의 체크리스트 ${i + 1}번`;
    if (!isRecord(item)) return fail(`${sub} 항목이 올바르지 않아요.`);
    if (typeof item.completed !== 'boolean') return fail(`${sub}의 'completed' 값이 올바르지 않아요.`);
    return {
      id: readString(item, 'id', sub, 200),
      title: readString(item, 'title', sub, MAX_TITLE, false),
      completed: item.completed,
    };
  });
}

function parseRecurrence(raw: unknown, where: string): Task['recurrence'] {
  if (raw === undefined || raw === null) return undefined;
  if (!isRecord(raw)) return fail(`${where}의 반복 설정이 올바르지 않아요.`);
  if (typeof raw.type !== 'string' || !RECURRENCES.includes(raw.type as RecurrenceType)) {
    return fail(`${where}의 반복 종류가 올바르지 않아요.`);
  }
  let daysOfWeek: number[] | undefined;
  if (raw.daysOfWeek !== undefined && raw.daysOfWeek !== null) {
    if (!Array.isArray(raw.daysOfWeek) || !raw.daysOfWeek.every((d) => Number.isInteger(d) && d >= 0 && d <= 6)) {
      return fail(`${where}의 반복 요일이 올바르지 않아요.`);
    }
    daysOfWeek = raw.daysOfWeek as number[];
  }
  return {
    type: raw.type as RecurrenceType,
    endDate: readOptionalDate(raw, 'endDate', where),
    lastCompletedDate: readOptionalDate(raw, 'lastCompletedDate', where),
    daysOfWeek,
  };
}

function parseTask(raw: unknown, index: number, categoryIds: Set<string>): Task {
  const where = `할 일 ${index + 1}번`;
  if (!isRecord(raw)) return fail(`${where} 항목이 올바르지 않아요.`);
  if (typeof raw.completed !== 'boolean') return fail(`${where}의 'completed' 값이 올바르지 않아요.`);
  if (typeof raw.priority !== 'string' || !PRIORITIES.includes(raw.priority as Priority)) {
    return fail(`${where}의 우선순위 값이 올바르지 않아요.`);
  }

  const categoryId = readString(raw, 'categoryId', where, 200);
  if (!categoryIds.has(categoryId)) return fail(`${where}이(가) 파일에 없는 카테고리를 가리키고 있어요.`);

  let tags: string[] | undefined;
  if (raw.tags !== undefined && raw.tags !== null) {
    if (!Array.isArray(raw.tags) || !raw.tags.every((t) => typeof t === 'string')) {
      return fail(`${where}의 태그 형식이 올바르지 않아요.`);
    }
    tags = raw.tags as string[];
  }

  let dueTime: string | undefined;
  if (raw.dueTime !== undefined && raw.dueTime !== null) {
    if (typeof raw.dueTime !== 'string' || !/^\d{2}:\d{2}(:\d{2})?$/.test(raw.dueTime)) {
      return fail(`${where}의 시간 형식이 올바르지 않아요.`);
    }
    dueTime = raw.dueTime;
  }

  return {
    id: readString(raw, 'id', where, 200),
    title: readString(raw, 'title', where, MAX_TITLE),
    description: readString(raw, 'description', where, MAX_DESCRIPTION, false),
    completed: raw.completed,
    dueDate: readOptionalDate(raw, 'dueDate', where),
    dueTime,
    priority: raw.priority as Priority,
    categoryId,
    createdAt: readDate(raw.createdAt, 'createdAt', where),
    updatedAt: readDate(raw.updatedAt, 'updatedAt', where),
    subTasks: parseSubTasks(raw.subTasks, where),
    recurrence: parseRecurrence(raw.recurrence, where),
    tags,
  };
}

function parseSettings(raw: unknown): AppSettings {
  if (raw === undefined || raw === null) return { ...DEFAULT_SETTINGS };
  if (!isRecord(raw)) return fail('설정 형식이 올바르지 않아요.');
  if (typeof raw.theme !== 'string' || !THEMES.includes(raw.theme as AppSettings['theme'])) {
    return fail('설정의 테마 값이 올바르지 않아요.');
  }
  if (typeof raw.defaultPriority !== 'string' || !PRIORITIES.includes(raw.defaultPriority as Priority)) {
    return fail('설정의 기본 우선순위 값이 올바르지 않아요.');
  }
  if (typeof raw.dateFormat !== 'string' || raw.dateFormat.length === 0 || raw.dateFormat.length > 50) {
    return fail('설정의 날짜 형식 값이 올바르지 않아요.');
  }
  if (raw.autoClassify !== undefined && typeof raw.autoClassify !== 'boolean') {
    return fail('설정의 자동 분류 값이 올바르지 않아요.');
  }
  const settings: AppSettings = {
    theme: raw.theme as AppSettings['theme'],
    dateFormat: raw.dateFormat,
    defaultPriority: raw.defaultPriority as Priority,
  };
  if (typeof raw.autoClassify === 'boolean') settings.autoClassify = raw.autoClassify;
  return settings;
}

function ensureUnique(ids: string[], label: string): void {
  const seen = new Set<string>();
  for (const id of ids) {
    if (seen.has(id)) fail(`${label} id '${id}'가 중복돼요.`);
    seen.add(id);
  }
}

/**
 * 백업 파일 내용을 검증해 AppState 로 바꾼다. 잘못된 파일이면 BackupError (한국어 이유 포함).
 * 저장소를 지우기 전에 호출해야 한다: 여기서 통과한 데이터만 저장소에 넣는다.
 */
export function parseBackup(jsonText: string): AppState {
  if (typeof jsonText !== 'string' || jsonText.trim() === '') return fail('파일이 비어 있어요.');
  if (jsonText.length > MAX_BACKUP_CHARS) return fail('파일이 너무 커요.');

  let data: unknown;
  try {
    data = JSON.parse(jsonText);
  } catch {
    return fail('JSON 파일이 아니에요. 이 앱에서 내보낸 파일을 선택해 주세요.');
  }

  if (!isRecord(data)) return fail('백업 파일 형식이 아니에요.');
  if (!Array.isArray(data.tasks)) return fail("백업 파일에 'tasks' 목록이 없어요.");
  if (!Array.isArray(data.categories)) return fail("백업 파일에 'categories' 목록이 없어요.");
  if (data.tasks.length > MAX_TASKS) return fail('할 일이 너무 많아요.');
  if (data.categories.length === 0) return fail('카테고리가 하나도 없는 파일이에요.');
  if (data.categories.length > MAX_CATEGORIES) return fail('카테고리가 너무 많아요.');

  const categories = data.categories.map(parseCategory);
  ensureUnique(categories.map((c) => c.id), '카테고리');
  const categoryIds = new Set(categories.map((c) => c.id));

  const tasks = data.tasks.map((raw, i) => parseTask(raw, i, categoryIds));
  ensureUnique(tasks.map((t) => t.id), '할 일');

  return { tasks, categories, settings: parseSettings(data.settings), lastSyncTime: new Date() };
}
