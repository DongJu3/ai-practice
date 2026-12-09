// 결과 저장/순위/통계 모듈 (3단계)
//
// results.json 형식 (data/results.json, 내보내기 파일 공통):
// {
//   "format": "ipq-results",
//   "version": 1,
//   "exportedAt": "ISO 시각",
//   "players": [
//     {
//       "profile": { "nickname": "닉네임", "createdAt": "ISO 시각" },
//       "records": [
//         {
//           "date": "YYYY-MM-DD", "timestamp": "ISO 시각", "mode": "normal|subject|wrong",
//           "totalQuestions": 20, "correctAnswers": 15, "wrongAnswers": 5, "score": 75,
//           "subjectScores": { "과목명": { "correct": 3, "total": 4 } },
//           "difficultyScores": { "초급": { "correct": 5, "total": 6 } }
//         }
//       ]
//     }
//   ]
// }

const RESULTS_FORMAT = 'ipq-results';
const RESULTS_VERSION = 1;
const NICKNAME_PATTERN = /^[가-힣A-Za-z0-9_]{2,12}$/;
const SUBJECT_ORDER = ['소프트웨어 설계', '소프트웨어 개발', '데이터베이스 구축', '프로그래밍 언어 활용', '정보시스템 구축관리'];

const results = {
    samplePlayers: null, // data/results.json 캐시

    // HTML 이스케이프 (가져온 파일의 닉네임 등은 신뢰할 수 없는 데이터)
    escapeHtml(text) {
        return String(text)
            .replace(/&/g, '&amp;')
            .replace(/</g, '&lt;')
            .replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;')
            .replace(/'/g, '&#39;');
    },

    // ---------- 공통 계산 ----------

    recordAccuracy(record) {
        return record.totalQuestions > 0 ? (record.correctAnswers / record.totalQuestions) * 100 : 0;
    },

    // 플레이어 요약: 최고 점수, 평균 정답률(회차별 정답률의 평균), 풀이 횟수
    summarize(records) {
        if (!records || records.length === 0) {
            return { attempts: 0, bestScore: null, avgAccuracy: null, totalQuestions: 0 };
        }
        const accuracies = records.map(r => this.recordAccuracy(r));
        return {
            attempts: records.length,
            bestScore: Math.max(...records.map(r => r.score)),
            avgAccuracy: accuracies.reduce((a, b) => a + b, 0) / accuracies.length,
            totalQuestions: records.reduce((sum, r) => sum + r.totalQuestions, 0)
        };
    },

    // 여러 기록의 과목별 점수 합산
    aggregateSubjects(records) {
        const totals = {};
        records.forEach(r => {
            Object.entries(r.subjectScores || {}).forEach(([subject, s]) => {
                if (!totals[subject]) totals[subject] = { correct: 0, total: 0 };
                totals[subject].correct += s.correct;
                totals[subject].total += s.total;
            });
        });
        return totals;
    },

    recordKey(record) {
        return record.timestamp || `${record.date}|${record.totalQuestions}|${record.correctAnswers}|${record.score}`;
    },

    sortRecordsNewestFirst(records) {
        return [...records].sort((a, b) =>
            (b.timestamp || b.date).localeCompare(a.timestamp || a.date));
    },

    // ---------- 검증 ----------

    // 점수 묶음({이름: {correct, total}}) 정리
    sanitizeScoreMap(map) {
        const clean = {};
        if (!map || typeof map !== 'object') return clean;
        Object.entries(map).forEach(([name, s]) => {
            const correct = Number(s && s.correct);
            const total = Number(s && s.total);
            if (Number.isInteger(correct) && Number.isInteger(total) && total >= 0 && correct >= 0 && correct <= total) {
                clean[String(name).slice(0, 30)] = { correct, total };
            }
        });
        return clean;
    },

    // 기록 하나를 검증하고 알려진 필드만 남김. 잘못되면 null
    sanitizeRecord(r) {
        if (!r || typeof r !== 'object') return null;
        const total = Number(r.totalQuestions);
        const correct = Number(r.correctAnswers);
        if (!Number.isInteger(total) || total <= 0) return null;
        if (!Number.isInteger(correct) || correct < 0 || correct > total) return null;
        const date = typeof r.date === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(r.date) ? r.date : null;
        if (!date) return null;

        const record = {
            date,
            totalQuestions: total,
            correctAnswers: correct,
            wrongAnswers: total - correct,
            score: Math.round((correct / total) * 100),
            subjectScores: this.sanitizeScoreMap(r.subjectScores),
            difficultyScores: this.sanitizeScoreMap(r.difficultyScores)
        };
        if (typeof r.timestamp === 'string' && !isNaN(Date.parse(r.timestamp))) record.timestamp = r.timestamp;
        if (['normal', 'subject', 'wrong'].includes(r.mode)) record.mode = r.mode;
        // 8강: 게임 모드 필드 (없으면 일반 모드)
        if (['speed', 'hint'].includes(r.gameMode)) {
            record.gameMode = r.gameMode;
            if (Number.isInteger(r.hintsUsed) && r.hintsUsed >= 0) record.hintsUsed = r.hintsUsed;
            if (Number.isInteger(r.gameScore) && r.gameScore >= 0 && r.gameScore <= 100) record.gameScore = r.gameScore;
        }
        return record;
    },

    // results.json 전체를 검증. 성공 시 { players: [{profile, records}] }, 실패 시 예외
    parseResultsData(data) {
        if (!data || typeof data !== 'object' || !Array.isArray(data.players)) {
            throw new Error('players 배열이 없습니다. results.json 형식이 아닙니다.');
        }
        if (data.version !== undefined && data.version > RESULTS_VERSION) {
            throw new Error(`지원하지 않는 버전입니다 (version ${data.version}).`);
        }
        const players = [];
        data.players.forEach(p => {
            const nickname = p && p.profile && typeof p.profile.nickname === 'string'
                ? p.profile.nickname.trim() : '';
            if (!NICKNAME_PATTERN.test(nickname)) return; // 프로필 화면과 같은 닉네임 규칙
            const records = Array.isArray(p.records)
                ? p.records.map(r => this.sanitizeRecord(r)).filter(Boolean) : [];
            players.push({
                profile: {
                    nickname,
                    createdAt: typeof p.profile.createdAt === 'string' && !isNaN(Date.parse(p.profile.createdAt))
                        ? p.profile.createdAt : null
                },
                records: this.sortRecordsNewestFirst(records).slice(0, 100)
            });
        });
        return { players };
    },

    // ---------- 내보내기 / 가져오기 ----------

    buildExportData() {
        const profile = storage.getProfile();
        return {
            format: RESULTS_FORMAT,
            version: RESULTS_VERSION,
            exportedAt: new Date().toISOString(),
            players: [
                {
                    profile: {
                        nickname: profile.nickname,
                        createdAt: profile.createdAt
                    },
                    records: storage.getStudyRecords()
                }
            ]
        };
    },

    exportResults() {
        if (!storage.getProfile().nickname) {
            this.showImportMessage('먼저 닉네임을 저장한 뒤 내보내세요.', 'error');
            return;
        }
        const data = this.buildExportData();
        const blob = new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' });
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'results.json';
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);

        this.showImportMessage(`결과를 내보냈습니다. (기록 ${data.players[0].records.length}개)`, 'success');
    },

    importResults(input) {
        const file = input.files && input.files[0];
        input.value = ''; // 같은 파일을 다시 선택할 수 있도록 초기화
        if (!file) return;

        const reader = new FileReader();
        reader.onload = () => {
            try {
                const text = String(reader.result).replace(/^﻿/, '');
                const parsed = this.parseResultsData(JSON.parse(text));
                const summary = this.applyImport(parsed.players);
                app.goToProfile(); // 화면 갱신 (메시지 초기화되므로 아래에서 다시 표시)
                this.showImportMessage(summary, 'success');
            } catch (e) {
                this.showImportMessage('가져오기 실패: ' + e.message, 'error');
            }
        };
        reader.onerror = () => this.showImportMessage('파일을 읽을 수 없습니다.', 'error');
        reader.readAsText(file, 'utf-8');
    },

    // 가져온 플레이어 반영 규칙
    // 1) 내 닉네임과 같은 플레이어 → 내 학습 기록에 병합 (중복 제거)
    // 2) 내 닉네임이 없고 파일에 플레이어가 1명 → 그 프로필과 기록을 내 것으로 복원
    // 3) 그 외 → 리더보드용 다른 플레이어로 저장 (같은 닉네임이면 교체)
    applyImport(players) {
        if (players.length === 0) throw new Error('불러올 플레이어가 없습니다.');

        let profile = storage.getProfile();
        const messages = [];

        if (!profile.nickname && players.length === 1) {
            profile = storage.saveProfile(players[0].profile.nickname);
            app.updateNavNickname();
            messages.push(`프로필 "${profile.nickname}"을(를) 복원했습니다.`);
        }

        const imported = storage.getImportedPlayers();
        players.forEach(p => {
            if (p.profile.nickname === profile.nickname) {
                const mine = storage.getStudyRecords();
                const keys = new Set(mine.map(r => this.recordKey(r)));
                const added = p.records.filter(r => !keys.has(this.recordKey(r)));
                storage.setStudyRecords(this.sortRecordsNewestFirst(mine.concat(added)));
                messages.push(`내 기록에 ${added.length}개를 추가했습니다.`);
            } else {
                const idx = imported.findIndex(x => x.profile.nickname === p.profile.nickname);
                if (idx >= 0) imported[idx] = p; else imported.push(p);
                messages.push(`플레이어 "${p.profile.nickname}" 기록 ${p.records.length}개를 순위표에 반영했습니다.`);
            }
        });
        storage.saveImportedPlayers(imported);
        return messages.join(' ');
    },

    showImportMessage(text, type) {
        const el = document.getElementById('importMessage');
        if (!el) return;
        el.textContent = text;
        el.className = 'form-message ' + type;
    },

    // ---------- 리더보드 ----------

    async loadSamplePlayers() {
        if (this.samplePlayers) return this.samplePlayers;
        try {
            const response = await fetch('data/results.json');
            if (!response.ok) throw new Error(`HTTP ${response.status}`);
            this.samplePlayers = this.parseResultsData(await response.json()).players;
        } catch (e) {
            console.warn('샘플 결과(data/results.json) 로드 실패:', e);
            this.samplePlayers = [];
        }
        return this.samplePlayers;
    },

    async getLeaderboardPlayers() {
        const profile = storage.getProfile();
        const byName = new Map();

        (await this.loadSamplePlayers()).forEach(p =>
            byName.set(p.profile.nickname, { nickname: p.profile.nickname, records: p.records, source: '샘플' }));
        storage.getImportedPlayers().forEach(p =>
            byName.set(p.profile.nickname, { nickname: p.profile.nickname, records: p.records, source: '가져옴' }));

        // 내 기록은 항상 로컬 데이터를 사용 (같은 닉네임의 샘플/가져온 항목은 대체)
        const myName = profile.nickname || '닉네임 미설정';
        byName.set(myName, { nickname: myName, records: storage.getStudyRecords(), source: '나', isMe: true });

        return Array.from(byName.values())
            .map(p => ({ ...p, ...this.summarize(p.records) }))
            .filter(p => p.attempts > 0)
            .sort((a, b) =>
                b.bestScore - a.bestScore ||
                b.avgAccuracy - a.avgAccuracy ||
                b.attempts - a.attempts);
    },

    async renderLeaderboard() {
        const tbody = document.getElementById('leaderboardBody');
        const note = document.getElementById('leaderboardNote');
        tbody.innerHTML = '<tr><td colspan="5">불러오는 중...</td></tr>';

        const players = await this.getLeaderboardPlayers();
        const hasMine = players.some(p => p.isMe);

        if (players.length === 0) {
            tbody.innerHTML = '<tr><td colspan="5" style="padding: 30px;">순위 기록이 없습니다.</td></tr>';
        } else {
            tbody.innerHTML = '';
            let rank = 0;
            players.forEach((p, i) => {
                // 최고 점수와 평균 정답률이 모두 같으면 같은 순위
                const prev = players[i - 1];
                if (!prev || prev.bestScore !== p.bestScore || prev.avgAccuracy.toFixed(1) !== p.avgAccuracy.toFixed(1)) {
                    rank = i + 1;
                }
                const medal = ['🥇', '🥈', '🥉'][rank - 1] || rank;
                const row = document.createElement('tr');
                if (p.isMe) row.className = 'my-row';
                row.innerHTML = `
                    <td class="rank-cell">${medal}</td>
                    <td class="player-cell">${this.escapeHtml(p.nickname)}
                        <span class="source-tag ${p.isMe ? 'me' : ''}">${p.source}</span></td>
                    <td>${p.bestScore}점</td>
                    <td>${p.avgAccuracy.toFixed(1)}%</td>
                    <td>${p.attempts}회</td>
                `;
                tbody.appendChild(row);
            });
        }

        note.textContent = hasMine
            ? '내 기록은 노란색으로 강조됩니다. 다른 플레이어 결과는 프로필 화면의 [결과 가져오기]로 추가할 수 있습니다.'
            : '아직 내 기록이 없습니다. 퀴즈를 완료하면 순위표에 추가됩니다.';
    },

    // ---------- 통계 대시보드 ----------

    renderStats() {
        const records = storage.getStudyRecords();
        const profile = storage.getProfile();
        const s = this.summarize(records);

        document.getElementById('statsOwner').textContent =
            `${profile.nickname || '닉네임 미설정'}님의 학습 통계`;
        document.getElementById('statTotalAttempts').textContent = s.attempts + '회';
        document.getElementById('statTotalQuestions').textContent = s.totalQuestions + '문제';
        document.getElementById('statAvgAccuracy').textContent =
            s.avgAccuracy === null ? '-' : s.avgAccuracy.toFixed(1) + '%';
        document.getElementById('statBestScore').textContent =
            s.bestScore === null ? '-' : s.bestScore + '점';

        // 과목별 정답률 (퀴즈 결과 화면과 같은 막대 목록)
        const subjectTotals = this.aggregateSubjects(records);
        const subjects = SUBJECT_ORDER.concat(Object.keys(subjectTotals).filter(x => !SUBJECT_ORDER.includes(x)));
        quiz.renderRateList('statsSubjectList', subjects, subjectTotals);

        // 최근 점수 추이 (오래된 것 → 최신, 최대 10회)
        const recent = this.sortRecordsNewestFirst(records).slice(0, 10).reverse();
        this.renderTrendChart(recent);
        document.getElementById('scoreTrendTable').innerHTML = recent.length === 0
            ? '<tr><td colspan="4">기록이 없습니다.</td></tr>'
            : recent.map((r, i) => `
                <tr><td>${i + 1}</td><td>${r.date}</td><td>${r.score}점</td>
                <td>${r.correctAnswers} / ${r.totalQuestions}</td></tr>`).join('');
    },

    // 단일 시리즈 꺾은선 차트 (SVG). y축 0~100점 고정
    renderTrendChart(points) {
        const container = document.getElementById('scoreTrendChart');
        if (points.length === 0) {
            container.innerHTML = '<div class="chart-empty">퀴즈를 완료하면 점수 추이가 표시됩니다.</div>';
            return;
        }

        const W = 640, H = 240;
        const pad = { top: 20, right: 40, bottom: 36, left: 44 };
        const plotW = W - pad.left - pad.right;
        const plotH = H - pad.top - pad.bottom;
        const x = i => pad.left + (points.length === 1 ? plotW / 2 : (i / (points.length - 1)) * plotW);
        const y = v => pad.top + plotH - (v / 100) * plotH;

        const grid = [0, 25, 50, 75, 100].map(v => `
            <line class="chart-grid" x1="${pad.left}" x2="${W - pad.right}" y1="${y(v)}" y2="${y(v)}"></line>
            <text class="chart-axis" x="${pad.left - 8}" y="${y(v) + 4}" text-anchor="end">${v}</text>`).join('');

        const xLabels = points.map((p, i) => `
            <text class="chart-axis" x="${x(i)}" y="${H - pad.bottom + 20}" text-anchor="middle">${i + 1}회</text>`).join('');

        const path = points.map((p, i) => `${i === 0 ? 'M' : 'L'}${x(i)},${y(p.score)}`).join(' ');

        const dots = points.map((p, i) => `
            <circle class="chart-dot" cx="${x(i)}" cy="${y(p.score)}" r="4"></circle>
            <circle class="chart-hit" cx="${x(i)}" cy="${y(p.score)}" r="14" data-index="${i}"></circle>`).join('');

        const last = points[points.length - 1];
        const lastLabel = `<text class="chart-label" x="${x(points.length - 1) + 10}" y="${y(last.score) + 4}">${last.score}</text>`;

        container.innerHTML = `
            <svg viewBox="0 0 ${W} ${H}" role="img" aria-label="최근 ${points.length}회 점수 추이 꺾은선 차트">
                ${grid}${xLabels}
                <path class="chart-line" d="${path}"></path>
                ${dots}${lastLabel}
            </svg>
            <div class="chart-tooltip" style="display: none;"></div>`;

        // 호버 툴팁
        const tooltip = container.querySelector('.chart-tooltip');
        container.querySelectorAll('.chart-hit').forEach(hit => {
            hit.addEventListener('mouseenter', () => {
                const p = points[Number(hit.dataset.index)];
                tooltip.innerHTML = `<strong>${p.score}점</strong><br>${p.date}<br>${p.correctAnswers} / ${p.totalQuestions} 정답`;
                const svgRect = container.querySelector('svg').getBoundingClientRect();
                const scale = svgRect.width / W;
                tooltip.style.left = (Number(hit.getAttribute('cx')) * scale) + 'px';
                tooltip.style.top = (Number(hit.getAttribute('cy')) * scale) + 'px';
                tooltip.style.display = 'block';
            });
            hit.addEventListener('mouseleave', () => { tooltip.style.display = 'none'; });
        });
    }
};
