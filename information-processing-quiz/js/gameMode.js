// 게임 모드 규칙 (순수 함수: 화면·localStorage에 의존하지 않아 Node로 테스트할 수 있다)
// 모드: normal(일반) / speed(스피드, 문제당 15초) / hint(힌트, 오답 보기 2개 삭제 + 점수 차감)
(function (root) {
    const GAME_MODES = {
        normal: {
            label: '일반 모드',
            icon: '🎯',
            timeLimitSec: null,
            hintPenalty: 0,
            rule: '시간 제한과 힌트가 없습니다. 점수 = 정답 수 ÷ 문제 수 × 100'
        },
        speed: {
            label: '스피드 모드',
            icon: '⚡',
            timeLimitSec: 15,
            hintPenalty: 0,
            rule: '문제당 15초. 시간이 지나면 오답 처리됩니다. 점수 = 정답 수 ÷ 문제 수 × 100'
        },
        hint: {
            label: '힌트 모드',
            icon: '💡',
            timeLimitSec: null,
            hintPenalty: 5,
            rule: '문제당 1번 힌트(오답 보기 2개 삭제)를 쓸 수 있고, 힌트 1번마다 최종 점수에서 5점을 뺍니다(0점 아래로는 내려가지 않음).'
        }
    };

    const MODE_IDS = Object.keys(GAME_MODES);

    function isValidMode(mode) {
        return typeof mode === 'string' && Object.prototype.hasOwnProperty.call(GAME_MODES, mode);
    }

    function getMode(mode) {
        return GAME_MODES[isValidMode(mode) ? mode : 'normal'];
    }

    // 힌트: 정답이 아닌 보기 번호(1~4) 중 서로 다른 2개를 고른다. rng 는 0 이상 1 미만을 돌려주는 함수.
    function pickHintRemovals(question, rng) {
        const random = typeof rng === 'function' ? rng : Math.random;
        const wrong = [];
        for (let n = 1; n <= question.choices.length; n++) {
            if (n !== question.answer) wrong.push(n);
        }
        const removals = [];
        while (removals.length < 2 && wrong.length > 0) {
            const i = Math.min(wrong.length - 1, Math.floor(random() * wrong.length));
            removals.push(wrong.splice(i, 1)[0]);
        }
        return removals.sort((a, b) => a - b);
    }

    // 점수 계산. score 는 기존 방식(정답률 환산, 순위·통계에 사용), gameScore 는 모드 규칙을 적용한 점수.
    function calcScores(gameMode, total, correct, hintsUsed) {
        const score = total > 0 ? Math.round((correct / total) * 100) : 0;
        const penalty = getMode(gameMode).hintPenalty * Math.max(0, hintsUsed || 0);
        return { score, gameScore: Math.max(0, score - penalty) };
    }

    // 남은 초(올림). 시간이 다 되면 0.
    function remainingSeconds(startMs, nowMs, limitSec) {
        return Math.max(0, Math.ceil(limitSec - (nowMs - startMs) / 1000));
    }

    const api = { GAME_MODES, MODE_IDS, isValidMode, getMode, pickHintRemovals, calcScores, remainingSeconds };

    if (typeof module !== 'undefined' && module.exports) {
        module.exports = api;
    } else {
        root.GameMode = api;
    }
})(typeof window !== 'undefined' ? window : globalThis);
