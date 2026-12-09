import { describe, expect, it } from 'vitest';
import { PAGE_ORDER, resolveShortcut, type KeyEventLike } from './shortcuts';

const idle = { modalOpen: false, helpOpen: false };
const key = (k: string, extra: Partial<KeyEventLike> = {}): KeyEventLike => ({ key: k, target: { tagName: 'BODY' }, ...extra });

describe('resolveShortcut', () => {
  it('N 은 새 할 일 (대소문자, 한글 자판 ㅜ 모두)', () => {
    expect(resolveShortcut(key('n'), idle)).toEqual({ type: 'new-task' });
    expect(resolveShortcut(key('N'), idle)).toEqual({ type: 'new-task' });
    expect(resolveShortcut(key('ㅜ'), idle)).toEqual({ type: 'new-task' });
  });

  it('1~5 는 페이지 이동, 그 밖의 숫자는 무시', () => {
    PAGE_ORDER.forEach((page, i) => {
      expect(resolveShortcut(key(String(i + 1)), idle)).toEqual({ type: 'navigate', page });
    });
    for (const k of ['0', '6', '9', '10', 'a']) expect(resolveShortcut(key(k), idle)).toBeNull();
  });

  it('? 는 안내 열기', () => {
    expect(resolveShortcut(key('?'), idle)).toEqual({ type: 'help' });
  });

  it('Esc 는 창이 열려 있을 때만 닫기', () => {
    expect(resolveShortcut(key('Escape'), idle)).toBeNull();
    expect(resolveShortcut(key('Escape'), { modalOpen: true, helpOpen: false })).toEqual({ type: 'close' });
    expect(resolveShortcut(key('Escape'), { modalOpen: false, helpOpen: true })).toEqual({ type: 'close' });
  });

  it('입력 칸에서 글을 쓰는 중에는 반응하지 않는다', () => {
    for (const tagName of ['INPUT', 'TEXTAREA', 'SELECT', 'input']) {
      expect(resolveShortcut(key('n', { target: { tagName } }), idle)).toBeNull();
      expect(resolveShortcut(key('1', { target: { tagName } }), idle)).toBeNull();
    }
    expect(resolveShortcut(key('n', { target: { tagName: 'DIV', isContentEditable: true } }), idle)).toBeNull();
  });

  it('글자를 쓰는 input 종류(text, search, number 등)는 모두 막는다', () => {
    for (const type of ['text', 'search', 'number', 'email', 'password', 'date', 'time', 'TEXT', undefined]) {
      expect(resolveShortcut(key('n', { target: { tagName: 'INPUT', type } }), idle)).toBeNull();
    }
  });

  it('체크박스·라디오·버튼 등에 포커스가 남아 있어도 단축키는 동작한다', () => {
    for (const type of ['checkbox', 'radio', 'button', 'submit', 'range', 'file', 'CHECKBOX']) {
      expect(resolveShortcut(key('n', { target: { tagName: 'INPUT', type } }), idle)).toEqual({ type: 'new-task' });
    }
    expect(resolveShortcut(key('3', { target: { tagName: 'BUTTON' } }), idle)).toEqual({ type: 'navigate', page: 'calendar' });
  });

  it('입력 칸에서도 Esc 는 열린 창을 닫는다', () => {
    expect(resolveShortcut(key('Escape', { target: { tagName: 'INPUT' } }), { modalOpen: true, helpOpen: false })).toEqual({
      type: 'close',
    });
  });

  it('Ctrl/Alt/Meta 조합은 브라우저 단축키와 겹치지 않게 무시', () => {
    for (const mod of ['ctrlKey', 'altKey', 'metaKey'] as const) {
      expect(resolveShortcut(key('n', { [mod]: true }), idle)).toBeNull();
      expect(resolveShortcut(key('1', { [mod]: true }), idle)).toBeNull();
    }
  });

  it('한글 조합 중(IME)에는 반응하지 않는다', () => {
    expect(resolveShortcut(key('n', { isComposing: true }), idle)).toBeNull();
    expect(resolveShortcut(key('Escape', { isComposing: true }), { modalOpen: true, helpOpen: false })).toBeNull();
  });

  it('창이 열려 있으면 다른 단축키는 막는다', () => {
    for (const state of [{ modalOpen: true, helpOpen: false }, { modalOpen: false, helpOpen: true }]) {
      expect(resolveShortcut(key('n'), state)).toBeNull();
      expect(resolveShortcut(key('2'), state)).toBeNull();
      expect(resolveShortcut(key('?'), state)).toBeNull();
    }
  });

  it('대상이 없는 이벤트도 안전하다', () => {
    expect(resolveShortcut({ key: 'n' }, idle)).toEqual({ type: 'new-task' });
    expect(resolveShortcut({ key: 'n', target: null }, idle)).toEqual({ type: 'new-task' });
  });
});
