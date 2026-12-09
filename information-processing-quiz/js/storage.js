// localStorage 관리 모듈

const storage = {
    // 오답노트 저장/로드
    saveWrongNote(questionId, question, myAnswer, correctAnswer, explanation, subject) {
        const wrongNotes = this.getWrongNotes();
        const existingIndex = wrongNotes.findIndex(note => note.questionId === questionId);

        if (existingIndex >= 0) {
            // 기존 오답 업데이트 (틀린 횟수 증가)
            wrongNotes[existingIndex].wrongCount++;
            wrongNotes[existingIndex].lastWrongDate = new Date().toISOString().split('T')[0];
        } else {
            // 새로운 오답 추가
            wrongNotes.push({
                questionId,
                question,
                myAnswer,
                correctAnswer,
                explanation,
                subject,
                wrongCount: 1,
                lastWrongDate: new Date().toISOString().split('T')[0]
            });
        }

        localStorage.setItem('wrongNotes', JSON.stringify(wrongNotes));
    },

    getWrongNotes() {
        const data = localStorage.getItem('wrongNotes');
        return data ? JSON.parse(data) : [];
    },

    removeWrongNote(questionId) {
        const wrongNotes = this.getWrongNotes();
        const filtered = wrongNotes.filter(note => note.questionId !== questionId);
        localStorage.setItem('wrongNotes', JSON.stringify(filtered));
    },

    clearWrongNotes() {
        localStorage.removeItem('wrongNotes');
    },

    // 학습 기록 저장/로드
    // extra: { mode, difficultyScores } (선택) - 3단계에서 추가된 필드
    //        { gameMode, hintsUsed, gameScore } (선택) - 8강에서 추가된 게임 모드 필드
    saveStudyRecord(totalQuestions, correctAnswers, wrongAnswers, subjectScores, extra = {}) {
        const records = this.getStudyRecords();
        const score = Math.round((correctAnswers / totalQuestions) * 100);
        const now = new Date();

        const record = {
            date: now.toISOString().split('T')[0],
            timestamp: now.toISOString(),
            mode: extra.mode || 'normal',
            totalQuestions,
            correctAnswers,
            wrongAnswers,
            score,
            subjectScores,
            difficultyScores: extra.difficultyScores || {}
        };
        // 게임 모드는 일반이 아닐 때만 기록한다 (필드가 없으면 일반 모드로 본다)
        if (extra.gameMode && extra.gameMode !== 'normal') {
            record.gameMode = extra.gameMode;
            record.gameScore = extra.gameScore;
            if (extra.gameMode === 'hint') record.hintsUsed = extra.hintsUsed || 0;
        }
        records.unshift(record);

        // 최근 100개 기록만 유지
        if (records.length > 100) {
            records.pop();
        }

        localStorage.setItem('studyRecords', JSON.stringify(records));
    },

    getStudyRecords() {
        const data = localStorage.getItem('studyRecords');
        return data ? JSON.parse(data) : [];
    },

    clearStudyRecords() {
        localStorage.removeItem('studyRecords');
    },

    // 학습 기록 전체 교체 (가져오기 병합 후 사용, 최신순 100개 유지)
    setStudyRecords(records) {
        localStorage.setItem('studyRecords', JSON.stringify(records.slice(0, 100)));
    },

    // 프로필 (닉네임)
    getProfile() {
        const data = localStorage.getItem('profile');
        const profile = data ? JSON.parse(data) : null;
        return profile && typeof profile.nickname === 'string'
            ? profile
            : { nickname: '', createdAt: null, updatedAt: null };
    },

    saveProfile(nickname) {
        const profile = this.getProfile();
        const now = new Date().toISOString();
        const updated = {
            nickname,
            createdAt: profile.createdAt || now,
            updatedAt: now
        };
        localStorage.setItem('profile', JSON.stringify(updated));
        return updated;
    },

    // 가져오기로 불러온 다른 플레이어 결과 (리더보드용)
    getImportedPlayers() {
        const data = localStorage.getItem('importedPlayers');
        return data ? JSON.parse(data) : [];
    },

    saveImportedPlayers(players) {
        localStorage.setItem('importedPlayers', JSON.stringify(players));
    },

    // 현재 퀴즈 상태 저장/로드
    saveQuizState(state) {
        localStorage.setItem('currentQuizState', JSON.stringify(state));
    },

    getQuizState() {
        const data = localStorage.getItem('currentQuizState');
        return data ? JSON.parse(data) : null;
    },

    clearQuizState() {
        localStorage.removeItem('currentQuizState');
    }
};
