import { describe, expect, it } from 'vitest';
import type { AppState } from '../types';
import { BackupError, MAX_BACKUP_CHARS, parseBackup } from './backup';

// 앱의 "내보내기"와 같은 방식(JSON.stringify)으로 만든 정상 백업: 날짜가 문자열이 된다
const validState = (): AppState => ({
  tasks: [
    {
      id: 'task_1',
      title: '시험 공부',
      description: '2장까지',
      completed: false,
      dueDate: new Date('2026-12-20T00:00:00Z'),
      dueTime: '09:30',
      priority: 'high',
      categoryId: 'cat_study',
      createdAt: new Date('2026-12-01T01:00:00Z'),
      updatedAt: new Date('2026-12-02T01:00:00Z'),
      subTasks: [{ id: 'sub_1', title: '1장', completed: true }],
      recurrence: { type: 'weekly', endDate: new Date('2027-01-31T00:00:00Z'), daysOfWeek: [1, 3] },
      tags: ['시험'],
    },
    {
      id: 'task_2',
      title: '운동하기',
      description: '',
      completed: true,
      priority: 'low',
      categoryId: 'cat_exercise',
      createdAt: new Date('2026-12-03T01:00:00Z'),
      updatedAt: new Date('2026-12-03T01:00:00Z'),
      subTasks: [],
    },
  ],
  categories: [
    { id: 'cat_study', name: '공부', color: '#3b82f6', createdAt: new Date('2026-11-01T00:00:00Z') },
    { id: 'cat_exercise', name: '운동', color: '#10b981', createdAt: new Date('2026-11-01T00:00:00Z') },
  ],
  settings: { theme: 'dark', dateFormat: 'yyyy-MM-dd', defaultPriority: 'medium', autoClassify: false },
  lastSyncTime: new Date('2026-12-09T00:00:00Z'),
});

const asJson = (value: unknown) => JSON.stringify(value);

// 정상 백업을 JSON 객체로 바꿔 한 부분만 망가뜨리는 도우미
const mutate = (change: (data: any) => void): string => {
  const data = JSON.parse(asJson(validState()));
  change(data);
  return asJson(data);
};

const rejection = (text: string): string => {
  try {
    parseBackup(text);
  } catch (error) {
    expect(error).toBeInstanceOf(BackupError);
    return (error as BackupError).message;
  }
  throw new Error('거절되어야 하는 파일이 통과했어요');
};

describe('parseBackup: 정상 파일', () => {
  it('내보내기 형식을 읽고 날짜 문자열을 Date 로 되돌린다', () => {
    const result = parseBackup(asJson(validState()));
    expect(result.tasks).toHaveLength(2);
    expect(result.categories).toHaveLength(2);

    const task = result.tasks[0];
    expect(task.createdAt).toBeInstanceOf(Date);
    expect(task.updatedAt).toBeInstanceOf(Date);
    expect(task.dueDate).toBeInstanceOf(Date);
    expect(task.dueDate?.toISOString()).toBe('2026-12-20T00:00:00.000Z');
    expect(task.recurrence?.endDate).toBeInstanceOf(Date);
    expect(task.recurrence?.daysOfWeek).toEqual([1, 3]);
    expect(task.subTasks[0]).toEqual({ id: 'sub_1', title: '1장', completed: true });
    expect(result.categories[0].createdAt).toBeInstanceOf(Date);
    expect(result.settings).toEqual({ theme: 'dark', dateFormat: 'yyyy-MM-dd', defaultPriority: 'medium', autoClassify: false });
    expect(result.lastSyncTime).toBeInstanceOf(Date);
  });

  it('마감일이 없는 할 일은 dueDate 가 비어 있다', () => {
    expect(parseBackup(asJson(validState())).tasks[1].dueDate).toBeUndefined();
  });

  it('settings 가 없으면 기본 설정을 쓴다', () => {
    const result = parseBackup(mutate((d) => delete d.settings));
    expect(result.settings).toEqual({ theme: 'system', dateFormat: 'yyyy-MM-dd', defaultPriority: 'medium' });
  });

  it('예전 백업처럼 autoClassify 가 없어도 통과한다', () => {
    const result = parseBackup(mutate((d) => delete d.settings.autoClassify));
    expect(result.settings.autoClassify).toBeUndefined();
  });

  it('할 일이 0개여도 카테고리가 있으면 통과한다', () => {
    expect(parseBackup(mutate((d) => (d.tasks = []))).tasks).toEqual([]);
  });

  it('알 수 없는 필드는 버린다 (저장소에는 알려진 필드만 들어간다)', () => {
    const result = parseBackup(
      mutate((d) => {
        d.tasks[0].evil = '<script>';
        d.categories[0].extra = 1;
        d.hack = true;
      })
    );
    expect(Object.keys(result.tasks[0])).not.toContain('evil');
    expect(Object.keys(result.categories[0])).not.toContain('extra');
  });

  it('초 단위가 붙은 시간(09:30:00)도 허용한다', () => {
    expect(parseBackup(mutate((d) => (d.tasks[0].dueTime = '09:30:00'))).tasks[0].dueTime).toBe('09:30:00');
  });
});

describe('parseBackup: 잘못된 파일은 거절한다', () => {
  it('JSON 이 아니거나 비어 있다', () => {
    expect(rejection('')).toContain('비어');
    expect(rejection('   ')).toContain('비어');
    expect(rejection('not json')).toContain('JSON');
    expect(rejection('{"tasks": [')).toContain('JSON');
  });

  it('최상위가 객체가 아니다', () => {
    for (const text of ['[]', '"hello"', '123', 'null', 'true']) {
      expect(() => parseBackup(text)).toThrow(BackupError);
    }
  });

  it("'tasks' 또는 'categories' 가 없거나 배열이 아니다", () => {
    expect(rejection(asJson({}))).toContain('tasks');
    expect(rejection(asJson({ tasks: [] }))).toContain('categories');
    expect(rejection(asJson({ tasks: {}, categories: [] }))).toContain('tasks');
    expect(rejection(asJson({ tasks: [], categories: 'x' }))).toContain('categories');
  });

  it('카테고리가 하나도 없다', () => {
    expect(rejection(mutate((d) => (d.categories = [], d.tasks = [])))).toContain('카테고리');
  });

  it('할 일 항목이 객체가 아니거나 필수 값이 틀렸다', () => {
    expect(rejection(mutate((d) => (d.tasks[0] = 'x')))).toContain('할 일 1번');
    expect(rejection(mutate((d) => delete d.tasks[0].id))).toContain("'id'");
    expect(rejection(mutate((d) => (d.tasks[0].id = '')))).toContain("'id'");
    expect(rejection(mutate((d) => (d.tasks[0].title = 123)))).toContain("'title'");
    expect(rejection(mutate((d) => (d.tasks[0].title = '   ')))).toContain("'title'");
    expect(rejection(mutate((d) => (d.tasks[0].completed = 'yes')))).toContain('completed');
    expect(rejection(mutate((d) => (d.tasks[1].priority = 'urgent')))).toContain('우선순위');
    expect(rejection(mutate((d) => delete d.tasks[1].priority))).toContain('우선순위');
  });

  it('날짜가 올바르지 않다', () => {
    expect(rejection(mutate((d) => (d.tasks[0].createdAt = 'yesterday')))).toContain('createdAt');
    expect(rejection(mutate((d) => delete d.tasks[0].updatedAt))).toContain('updatedAt');
    expect(rejection(mutate((d) => (d.tasks[0].dueDate = 'abc')))).toContain('dueDate');
    expect(rejection(mutate((d) => (d.categories[0].createdAt = {})))).toContain('createdAt');
  });

  it('없는 카테고리를 가리키는 할 일이 있다', () => {
    expect(rejection(mutate((d) => (d.tasks[0].categoryId = 'cat_missing')))).toContain('카테고리');
  });

  it('id 가 중복된다 (저장소에 넣다가 실패하는 것을 미리 막는다)', () => {
    expect(rejection(mutate((d) => (d.tasks[1].id = d.tasks[0].id)))).toContain('중복');
    expect(rejection(mutate((d) => (d.categories[1].id = d.categories[0].id)))).toContain('중복');
  });

  it('체크리스트·반복·태그·시간 형식이 틀렸다', () => {
    expect(rejection(mutate((d) => (d.tasks[0].subTasks = 'x')))).toContain('체크리스트');
    expect(rejection(mutate((d) => (d.tasks[0].subTasks[0].completed = 'no')))).toContain('completed');
    expect(rejection(mutate((d) => (d.tasks[0].recurrence.type = 'hourly')))).toContain('반복');
    expect(rejection(mutate((d) => (d.tasks[0].recurrence.daysOfWeek = [9])))).toContain('요일');
    expect(rejection(mutate((d) => (d.tasks[0].tags = [1, 2])))).toContain('태그');
    expect(rejection(mutate((d) => (d.tasks[0].dueTime = '9시')))).toContain('시간');
  });

  it('설정 값이 틀렸다', () => {
    expect(rejection(mutate((d) => (d.settings.theme = 'neon')))).toContain('테마');
    expect(rejection(mutate((d) => (d.settings.defaultPriority = 'x')))).toContain('우선순위');
    expect(rejection(mutate((d) => (d.settings.dateFormat = '')))).toContain('날짜 형식');
    expect(rejection(mutate((d) => (d.settings.autoClassify = 'on')))).toContain('자동 분류');
    expect(rejection(mutate((d) => (d.settings = 'x')))).toContain('설정');
  });

  it('너무 크거나 너무 긴 값이 있다', () => {
    expect(rejection('x'.repeat(MAX_BACKUP_CHARS + 1))).toContain('너무 커요');
    expect(rejection(mutate((d) => (d.tasks[0].title = 'a'.repeat(1001))))).toContain('너무 길어요');
  });

  it('오류 메시지는 한국어로 어느 항목인지 알려 준다', () => {
    const message = rejection(mutate((d) => (d.tasks[1].priority = 'urgent')));
    expect(message).toContain('할 일 2번');
  });
});
