// 게임 모드 규칙 테스트 (오프라인, 브라우저·AI 호출 없음)
// 실행: cd information-processing-quiz && node --test tests/gameMode.test.js
const test = require('node:test');
const assert = require('node:assert/strict');
const GameMode = require('../js/gameMode.js');

const question = { answer: 3, choices: ['a', 'b', 'c', 'd'] };

test('모드는 일반·스피드·힌트 3가지', () => {
    assert.deepEqual(GameMode.MODE_IDS, ['normal', 'speed', 'hint']);
    assert.equal(GameMode.getMode('speed').timeLimitSec, 15);
    assert.equal(GameMode.getMode('hint').hintPenalty, 5);
    assert.equal(GameMode.getMode('normal').timeLimitSec, null);
});

test('알 수 없는 모드는 일반 모드로 취급', () => {
    assert.equal(GameMode.isValidMode('turbo'), false);
    assert.equal(GameMode.isValidMode(undefined), false);
    assert.equal(GameMode.isValidMode('__proto__'), false);
    assert.equal(GameMode.getMode('turbo').label, '일반 모드');
});

test('힌트는 정답이 아닌 서로 다른 보기 2개를 지운다 (모든 난수 경우)', () => {
    for (const r of [0, 0.2, 0.34, 0.5, 0.67, 0.99, 0.999999]) {
        const removed = GameMode.pickHintRemovals(question, () => r);
        assert.equal(removed.length, 2);
        assert.notEqual(removed[0], removed[1]);
        assert.ok(!removed.includes(question.answer), `정답이 지워짐 (r=${r})`);
        assert.ok(removed.every(n => n >= 1 && n <= 4));
    }
});

test('힌트: 정답이 어느 번호여도 정답은 남는다', () => {
    for (let answer = 1; answer <= 4; answer++) {
        for (let i = 0; i < 50; i++) {
            const removed = GameMode.pickHintRemovals({ answer, choices: ['a', 'b', 'c', 'd'] });
            assert.ok(!removed.includes(answer));
            assert.equal(new Set(removed).size, 2);
        }
    }
});

test('일반·스피드: 점수는 정답률 환산이고 힌트 차감 없음', () => {
    assert.deepEqual(GameMode.calcScores('normal', 20, 15, 0), { score: 75, gameScore: 75 });
    assert.deepEqual(GameMode.calcScores('speed', 20, 15, 0), { score: 75, gameScore: 75 });
    // 일반·스피드에서는 hintsUsed 가 들어와도 차감하지 않는다
    assert.equal(GameMode.calcScores('normal', 20, 15, 4).gameScore, 75);
});

test('힌트 모드: 힌트 1번마다 5점 차감, 0점 아래로 내려가지 않음', () => {
    assert.deepEqual(GameMode.calcScores('hint', 20, 15, 3), { score: 75, gameScore: 60 });
    assert.equal(GameMode.calcScores('hint', 20, 20, 20).gameScore, 0);
    assert.equal(GameMode.calcScores('hint', 20, 2, 5).gameScore, 0);
    assert.equal(GameMode.calcScores('hint', 20, 20, 0).gameScore, 100);
});

test('문제 수 0이면 0점 (0으로 나누지 않음)', () => {
    assert.deepEqual(GameMode.calcScores('normal', 0, 0, 0), { score: 0, gameScore: 0 });
});

test('남은 시간: 15초 제한, 시간 초과는 0', () => {
    assert.equal(GameMode.remainingSeconds(1000, 1000, 15), 15);
    assert.equal(GameMode.remainingSeconds(1000, 1001, 15), 15);   // 올림
    assert.equal(GameMode.remainingSeconds(1000, 6000, 15), 10);
    assert.equal(GameMode.remainingSeconds(1000, 15999, 15), 1);
    assert.equal(GameMode.remainingSeconds(1000, 16000, 15), 0);   // 정확히 15초 경과 = 시간 초과
    assert.equal(GameMode.remainingSeconds(1000, 99999, 15), 0);
});
