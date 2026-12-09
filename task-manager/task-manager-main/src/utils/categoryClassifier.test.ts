import { describe, expect, it } from 'vitest';
import type { Task } from '../types';
import {
  classifyTitle,
  planReclassification,
  suggestForNewTask,
  type KeywordRules,
} from './categoryClassifier';

const ALL = ['cat_study', 'cat_project', 'cat_personal', 'cat_exercise', 'cat_other'];

const makeTask = (id: string, title: string, categoryId: string): Task => ({
  id,
  title,
  description: '',
  completed: false,
  priority: 'medium',
  categoryId,
  createdAt: new Date('2026-12-01T00:00:00Z'),
  updatedAt: new Date('2026-12-01T00:00:00Z'),
  subTasks: [],
});

describe('classifyTitle', () => {
  it('기본 키워드로 5개 카테고리 중 알맞은 곳을 추천한다', () => {
    expect(classifyTitle('토익 단어 암기하기', ALL)?.categoryId).toBe('cat_study');
    expect(classifyTitle('주간 회의 자료 준비', ALL)?.categoryId).toBe('cat_project');
    expect(classifyTitle('치과 예약', ALL)?.categoryId).toBe('cat_personal');
    expect(classifyTitle('저녁에 러닝 30분', ALL)?.categoryId).toBe('cat_exercise');
  });

  it('근거가 되는 키워드를 함께 돌려준다', () => {
    expect(classifyTitle('필라테스 수업', ALL)).toEqual({ categoryId: 'cat_exercise', keyword: '필라테스' });
  });

  it('맞는 키워드가 없으면 추천하지 않는다 (기타로 보내지도 않는다)', () => {
    expect(classifyTitle('멍때리기', ALL)).toBeNull();
    expect(classifyTitle('', ALL)).toBeNull();
    expect(classifyTitle('   ', ALL)).toBeNull();
  });

  it('일치한 키워드가 더 많은 카테고리가 이긴다', () => {
    // 프로젝트: 프로젝트·회의 / 운동: 운동
    expect(classifyTitle('프로젝트 회의 끝나고 운동', ALL)?.categoryId).toBe('cat_project');
  });

  it('개수가 같으면 더 긴 키워드가 이긴다', () => {
    // 공부: 공부(2자) / 운동: 스트레칭(4자)
    expect(classifyTitle('공부 중간에 스트레칭', ALL)?.categoryId).toBe('cat_exercise');
  });

  it('같은 키워드가 여러 번 나와도 한 번으로 센다', () => {
    const rules: KeywordRules = { cat_study: ['공부'], cat_exercise: ['운동', '달리기'] };
    expect(classifyTitle('공부 공부 공부 운동 달리기', ['cat_study', 'cat_exercise'], rules)?.categoryId).toBe(
      'cat_exercise'
    );
  });

  it('대소문자와 공백 차이를 무시한다', () => {
    expect(classifyTitle('  STUDY   plan ', ALL)?.categoryId).toBe('cat_study');
    expect(classifyTitle('책   읽기', ALL)?.categoryId).toBe('cat_study');
  });

  it('영문 키워드는 단어 경계로 비교한다 (다른 낱말의 일부는 무시)', () => {
    expect(classifyTitle('gym 가기', ALL)?.categoryId).toBe('cat_exercise');
    expect(classifyTitle('gymnastics', ALL)).toBeNull();
    expect(classifyTitle('prestudy', ALL)).toBeNull();
    expect(classifyTitle('bugfix', ALL)).toBeNull();
    expect(classifyTitle('fix bug!', ALL)?.categoryId).toBe('cat_project');
  });

  it('없는(삭제된) 카테고리는 추천하지 않는다', () => {
    expect(classifyTitle('운동하기', ['cat_study', 'cat_other'])).toBeNull();
    expect(classifyTitle('운동하기 시험', ['cat_study', 'cat_other'])?.categoryId).toBe('cat_study');
  });

  it('사용자 정의 규칙을 받을 수 있다 (키워드 목록은 설정)', () => {
    const rules: KeywordRules = { cat_custom: ['독서모임'] };
    expect(classifyTitle('독서모임 준비', ['cat_custom'], rules)).toEqual({
      categoryId: 'cat_custom',
      keyword: '독서모임',
    });
  });

  it('정규식 특수문자가 든 키워드도 안전하다', () => {
    const rules: KeywordRules = { cat_a: ['c++', 'a.b'] };
    expect(classifyTitle('C++ 공부', ['cat_a'], rules)?.categoryId).toBe('cat_a'); // c++ 는 부분 문자열로 비교
    expect(classifyTitle('axb', ['cat_a'], rules)).toBeNull(); // '.' 이 아무 글자와 맞으면 안 된다
    expect(classifyTitle('x a.b y', ['cat_a'], rules)?.categoryId).toBe('cat_a');
  });
});

describe('suggestForNewTask', () => {
  it('선택한 카테고리와 다를 때만 추천한다', () => {
    expect(suggestForNewTask('운동하기', 'cat_study', ALL)?.categoryId).toBe('cat_exercise');
    expect(suggestForNewTask('운동하기', 'cat_exercise', ALL)).toBeNull();
  });

  it('추천이 없으면 null', () => {
    expect(suggestForNewTask('아무 말', 'cat_study', ALL)).toBeNull();
  });
});

describe('planReclassification', () => {
  it('바뀔 할 일만 계획에 넣는다', () => {
    const tasks = [
      makeTask('t1', '운동하기', 'cat_study'), // → 운동
      makeTask('t2', '시험 공부', 'cat_study'), // 이미 맞음
      makeTask('t3', '멍때리기', 'cat_other'), // 근거 없음
      makeTask('t4', '병원 가기', 'cat_other'), // → 개인
    ];
    const plan = planReclassification(tasks, ALL);
    expect(plan.map((c) => [c.taskId, c.from, c.to])).toEqual([
      ['t1', 'cat_study', 'cat_exercise'],
      ['t4', 'cat_other', 'cat_personal'],
    ]);
    expect(plan[0].keyword).toBe('운동');
  });

  it('할 일이 없으면 빈 목록, 원본 배열은 바꾸지 않는다', () => {
    expect(planReclassification([], ALL)).toEqual([]);
    const tasks = [makeTask('t1', '운동하기', 'cat_study')];
    planReclassification(tasks, ALL);
    expect(tasks[0].categoryId).toBe('cat_study');
  });
});
