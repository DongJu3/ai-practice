// 퀴즈 진행 로직 모듈

const quiz = {
    currentQuestions: [],
    currentQuestionIndex: 0,
    userAnswers: [],
    isAnswered: false,
    quizMode: 'normal', // 문제 출처: 'normal', 'subject', 'wrong'
    gameMode: 'normal', // 게임 모드: 'normal', 'speed', 'hint' (js/gameMode.js)
    subjectScores: {},
    difficultyScores: {},
    hintRemoved: [],    // 문제별로 힌트가 지운 보기 번호 (사용 안 했으면 null)
    timerId: null,
    questionStartMs: 0,

    // 표준 퀴즈 시작 (20문제, 5개 과목 균등). gameMode: 모드 선택 화면에서 고른 게임 모드
    startQuiz(gameMode = 'normal') {
        this.quizMode = 'normal';
        this.gameMode = GameMode.isValidMode(gameMode) ? gameMode : 'normal';
        this.currentQuestions = questionManager.getBalancedQuestions(20);
        this.initializeQuiz();
        this.displayQuestion();
    },

    // 과목별 퀴즈 시작
    startSubjectQuiz() {
        const subjects = this.getSelectedSubjects();
        const count = this.getSelectedQuestionCount();

        if (subjects.length === 0) {
            alert('최소 1개 이상의 과목을 선택해주세요.');
            return;
        }

        this.quizMode = 'subject';
        this.gameMode = 'normal'; // 게임 모드는 [퀴즈 시작]에서만 고른다
        this.currentQuestions = questionManager.getRandomQuestions(count, subjects);

        if (this.currentQuestions.length === 0) {
            alert('선택한 조건의 문제가 없습니다.');
            return;
        }

        this.initializeQuiz();
        this.displayQuestion();
    },

    // 오답 문제만 다시 풀기
    retakeWrongQuestions() {
        const wrongNotes = storage.getWrongNotes();

        if (wrongNotes.length === 0) {
            alert('오답 문제가 없습니다.');
            return;
        }

        this.quizMode = 'wrong';
        this.gameMode = 'normal';
        this.currentQuestions = wrongNotes
            .map(note => questionManager.getQuestionById(note.questionId))
            .filter(q => q !== undefined);

        if (this.currentQuestions.length === 0) {
            alert('오답 문제를 찾을 수 없습니다.');
            return;
        }

        this.currentQuestions = questionManager.shuffleArray(this.currentQuestions);
        this.initializeQuiz();
        this.displayQuestion();
    },

    // 퀴즈 초기화
    initializeQuiz() {
        this.currentQuestionIndex = 0;
        this.userAnswers = new Array(this.currentQuestions.length).fill(null);
        this.isAnswered = false;
        this.subjectScores = {};
        this.difficultyScores = {};
        this.hintRemoved = new Array(this.currentQuestions.length).fill(null);
        this.stopTimer();
        this.updateQuestionNav();
    },

    // 현재 문제 표시
    displayQuestion() {
        if (this.currentQuestionIndex >= this.currentQuestions.length) {
            this.showResults();
            return;
        }

        const question = this.currentQuestions[this.currentQuestionIndex];

        // 문제 정보 업데이트
        document.getElementById('questionNumber').textContent =
            `${this.currentQuestionIndex + 1} / ${this.currentQuestions.length}`;

        const score = this.userAnswers.filter((ans, idx) =>
            ans !== null && ans === this.currentQuestions[idx].answer
        ).length;
        document.getElementById('currentScore').textContent = `${score}점`;

        // 과목 배지
        document.getElementById('subjectBadge').textContent = question.subject;

        // 난이도 배지
        const difficultyBadge = document.getElementById('difficultyBadge');
        if (difficultyBadge) {
            difficultyBadge.textContent = question.difficulty || '';
            difficultyBadge.style.display = question.difficulty ? 'inline-block' : 'none';
        }

        // 문제 텍스트
        document.getElementById('questionText').textContent = question.question;

        // 선택지 생성
        const choicesContainer = document.getElementById('choicesContainer');
        choicesContainer.innerHTML = '';

        question.choices.forEach((choice, index) => {
            const btn = document.createElement('button');
            btn.className = 'choice-btn';
            btn.innerHTML = `
                <span class="choice-number">${String.fromCharCode(65 + index)}</span>
                <span class="choice-text">${choice}</span>
            `;
            btn.onclick = () => this.selectChoice(index + 1);

            const removed = this.hintRemoved[this.currentQuestionIndex];
            if (removed && removed.includes(index + 1)) {
                btn.disabled = true;
                btn.classList.add('eliminated');
                btn.setAttribute('aria-label', '힌트로 지운 보기');
            }

            if (this.isAnswered) {
                btn.disabled = true;
                if (index + 1 === question.answer) {
                    btn.classList.add('correct');
                } else if (index + 1 === this.userAnswers[this.currentQuestionIndex]) {
                    btn.classList.add('wrong');
                }
            } else if (this.userAnswers[this.currentQuestionIndex] === index + 1) {
                btn.classList.add('selected');
            }

            choicesContainer.appendChild(btn);
        });

        // 진행률 업데이트
        this.updateProgress();

        // 피드백 숨기기
        document.getElementById('answerFeedback').style.display = 'none';
        document.getElementById('confirmBtn').disabled = this.userAnswers[this.currentQuestionIndex] === null;
        document.getElementById('confirmBtn').style.display = 'block';
        document.getElementById('nextBtn').style.display = 'none';

        this.updateModeUI();
        if (!this.isAnswered) this.startTimer();
    },

    // ---- 게임 모드 ----

    // 모드별 화면 요소(모드 배지, 타이머, 힌트 버튼) 표시
    updateModeUI() {
        const mode = GameMode.getMode(this.gameMode);
        const badge = document.getElementById('modeBadge');
        badge.textContent = `${mode.icon} ${mode.label}`;
        badge.style.display = this.gameMode === 'normal' ? 'none' : 'inline-block';

        document.getElementById('timerBox').style.display = this.gameMode === 'speed' ? 'inline-block' : 'none';

        const hintBtn = document.getElementById('hintBtn');
        if (this.gameMode === 'hint') {
            const used = this.hintRemoved[this.currentQuestionIndex] !== null;
            hintBtn.style.display = 'block';
            hintBtn.disabled = used || this.isAnswered;
            hintBtn.textContent = used
                ? `💡 힌트 사용함 (이번 퀴즈 ${this.hintCount()}회)`
                : `💡 힌트 보기 (-${mode.hintPenalty}점)`;
        } else {
            hintBtn.style.display = 'none';
        }

        // 스피드 모드에서는 문제 번호를 눌러 건너뛸 수 없다
        document.getElementById('questionNav').classList.toggle('locked', this.gameMode === 'speed');
    },

    hintCount() {
        return this.hintRemoved.filter(r => r !== null).length;
    },

    // 힌트: 오답 보기 2개를 지운다 (문제당 1번, 답 확인 전에만)
    useHint() {
        if (this.gameMode !== 'hint' || this.isAnswered) return;
        const idx = this.currentQuestionIndex;
        if (this.hintRemoved[idx] !== null) return;

        const removed = GameMode.pickHintRemovals(this.currentQuestions[idx]);
        this.hintRemoved[idx] = removed;
        if (removed.includes(this.userAnswers[idx])) this.userAnswers[idx] = null; // 지워진 보기를 골라 뒀다면 선택 해제
        this.displayQuestion();
    },

    startTimer() {
        this.stopTimer();
        if (this.gameMode !== 'speed') return;
        this.questionStartMs = Date.now();
        this.renderTimer(GameMode.getMode('speed').timeLimitSec);
        this.timerId = setInterval(() => this.tickTimer(), 250);
    },

    stopTimer() {
        if (this.timerId !== null) {
            clearInterval(this.timerId);
            this.timerId = null;
        }
    },

    remainingSeconds() {
        return GameMode.remainingSeconds(this.questionStartMs, Date.now(), GameMode.getMode('speed').timeLimitSec);
    },

    tickTimer() {
        const remaining = this.remainingSeconds();
        this.renderTimer(remaining);
        if (remaining <= 0) this.timeUp();
    },

    renderTimer(seconds) {
        const box = document.getElementById('timerBox');
        box.textContent = `⏱ ${seconds}초`;
        box.classList.toggle('urgent', seconds <= 5);
    },

    // 시간 초과: 고른 답이 있어도 확인 전이면 오답(미답) 처리
    timeUp() {
        if (this.isAnswered || this.gameMode !== 'speed') return;
        this.stopTimer();
        this.userAnswers[this.currentQuestionIndex] = null;
        this.finishAnswer(this.currentQuestions[this.currentQuestionIndex], null);
    },

    // 선택지 선택
    selectChoice(choiceNumber) {
        if (this.isAnswered) return;

        this.userAnswers[this.currentQuestionIndex] = choiceNumber;

        // UI 업데이트
        document.querySelectorAll('.choice-btn').forEach((btn, idx) => {
            if (idx + 1 === choiceNumber) {
                btn.classList.add('selected');
            } else {
                btn.classList.remove('selected');
            }
        });

        // 정답 확인 버튼 활성화
        document.getElementById('confirmBtn').disabled = false;
    },

    // 정답 확인
    checkAnswer() {
        if (this.isAnswered) return;
        if (this.userAnswers[this.currentQuestionIndex] === null) return;

        // 스피드 모드: 타이머 틱 사이에 시간이 끝났다면 시간 초과가 먼저다
        if (this.gameMode === 'speed' && this.remainingSeconds() <= 0) {
            this.timeUp();
            return;
        }

        this.stopTimer();
        this.finishAnswer(
            this.currentQuestions[this.currentQuestionIndex],
            this.userAnswers[this.currentQuestionIndex]
        );
    },

    // 한 문제 마무리: 채점·피드백·오답노트·점수 집계. myAnswer 가 null 이면 시간 초과(미답)
    finishAnswer(question, myAnswer) {
        const isCorrect = myAnswer !== null && myAnswer === question.answer;
        const timedOut = myAnswer === null;

        this.isAnswered = true;

        // 선택지 버튼 비활성화
        document.querySelectorAll('.choice-btn').forEach((btn, idx) => {
            btn.disabled = true;
            if (idx + 1 === question.answer) {
                btn.classList.add('correct');
            } else if (idx + 1 === myAnswer && !isCorrect) {
                btn.classList.add('wrong');
            }
        });

        // 피드백 표시
        const feedbackDiv = document.getElementById('answerFeedback');
        const messageDiv = document.getElementById('feedbackMessage');
        const detailsDiv = document.getElementById('feedbackDetails');

        if (isCorrect) {
            messageDiv.textContent = '✓ 정답입니다!';
            messageDiv.className = 'feedback-message correct';
        } else {
            messageDiv.textContent = timedOut ? '⏰ 시간 초과! 오답으로 처리됩니다.' : '✗ 틀렸습니다.';
            messageDiv.className = 'feedback-message wrong';

            // 오답노트에 저장
            storage.saveWrongNote(
                question.id,
                question.question,
                myAnswer,
                question.answer,
                question.explanation,
                question.subject
            );
        }

        const myAnswerText = timedOut ? '' : question.choices[myAnswer - 1];
        const correctAnswerText = question.choices[question.answer - 1];
        const myAnswerLabel = timedOut ? '미답' : String.fromCharCode(64 + myAnswer);

        detailsDiv.innerHTML = `
            <p><strong>내 답:</strong> <span class="feedback-details-answer">${myAnswerLabel}</span> ${myAnswerText}</p>
            <p><strong>정답:</strong> <span class="feedback-details-answer">${String.fromCharCode(64 + question.answer)}</span> ${correctAnswerText}</p>
            <div class="wrong-note-explanation"><strong>해설:</strong> ${question.explanation}</div>
        `;

        feedbackDiv.style.display = 'block';

        // 버튼 표시 변경
        document.getElementById('confirmBtn').style.display = 'none';
        document.getElementById('nextBtn').style.display = 'block';

        // 과목별 점수 기록
        if (!this.subjectScores[question.subject]) {
            this.subjectScores[question.subject] = { correct: 0, total: 0 };
        }
        this.subjectScores[question.subject].total++;
        if (isCorrect) {
            this.subjectScores[question.subject].correct++;
        }

        // 난이도별 점수 기록
        if (question.difficulty) {
            if (!this.difficultyScores[question.difficulty]) {
                this.difficultyScores[question.difficulty] = { correct: 0, total: 0 };
            }
            this.difficultyScores[question.difficulty].total++;
            if (isCorrect) {
                this.difficultyScores[question.difficulty].correct++;
            }
        }
    },

    // 다음 문제
    nextQuestion() {
        this.stopTimer();
        this.currentQuestionIndex++;
        this.isAnswered = false;
        this.displayQuestion();
    },

    // 다시 풀기
    retakeQuiz() {
        this.initializeQuiz();
        this.displayQuestion();
        app.showScreen('quizScreen'); // 결과 화면에서 눌렀을 때 퀴즈 화면으로 돌아간다
    },

    // 결과 표시
    showResults() {
        this.stopTimer();
        const correctCount = this.userAnswers.filter((ans, idx) =>
            ans === this.currentQuestions[idx].answer
        ).length;
        const wrongCount = this.currentQuestions.length - correctCount;
        const hintsUsed = this.hintCount();
        const { score, gameScore } = GameMode.calcScores(
            this.gameMode, this.currentQuestions.length, correctCount, hintsUsed
        );

        // 결과 정보 업데이트
        document.getElementById('totalQuestions').textContent = this.currentQuestions.length;
        document.getElementById('correctAnswers').textContent = correctCount;
        document.getElementById('wrongAnswers').textContent = wrongCount;
        document.getElementById('finalScore').textContent = gameScore + '점';

        // 게임 모드 표시 (힌트 모드는 사용 횟수와 차감 점수도)
        const mode = GameMode.getMode(this.gameMode);
        document.getElementById('resultMode').textContent = `${mode.icon} ${mode.label}`;
        const hintInfo = document.getElementById('resultHintInfo');
        if (this.gameMode === 'hint') {
            hintInfo.textContent = `힌트 ${hintsUsed}회 사용 → ${score - gameScore}점 차감 (정답률 환산 ${score}점 → ${gameScore}점)`;
            hintInfo.style.display = 'block';
        } else {
            hintInfo.style.display = 'none';
        }

        // 정답률 (소수점 첫째 자리)
        const accuracy = (correctCount / this.currentQuestions.length) * 100;
        document.getElementById('accuracyRate').textContent = accuracy.toFixed(1) + '%';

        // 과목별 결과 (맞힌 수 / 푼 수 + 정답률 막대)
        const subjects = questionManager.getAllSubjects();
        this.renderRateList('subjectResults', subjects, this.subjectScores);

        // 난이도별 결과
        this.renderRateList('difficultyResults', ['초급', '중급', '상급'], this.difficultyScores);

        // 닉네임 미설정 안내
        const hint = document.getElementById('resultNicknameHint');
        if (hint) {
            hint.style.display = storage.getProfile().nickname ? 'none' : 'block';
        }

        // 학습 기록 저장
        storage.saveStudyRecord(
            this.currentQuestions.length,
            correctCount,
            wrongCount,
            this.subjectScores,
            {
                mode: this.quizMode,
                difficultyScores: this.difficultyScores,
                gameMode: this.gameMode,
                hintsUsed,
                gameScore
            }
        );

        // 화면 전환
        app.showScreen('resultScreen');
    },

    // 항목별 정답률 목록 렌더링 (과목별/난이도별 공용)
    renderRateList(containerId, names, scoresMap) {
        const container = document.getElementById(containerId);
        if (!container) return;
        container.innerHTML = '';

        names.forEach(name => {
            const scores = scoresMap[name] || { correct: 0, total: 0 };
            const rate = scores.total > 0 ? Math.round((scores.correct / scores.total) * 100) : null;
            const div = document.createElement('div');
            div.className = 'subject-result-item rate-item';
            div.innerHTML = `
                <div class="rate-row">
                    <span class="subject-result-name">${name}</span>
                    <span class="subject-result-score">${scores.correct} / ${scores.total}
                        <span class="rate-percent">${rate === null ? '-' : rate + '%'}</span></span>
                </div>
                <div class="rate-bar"><div class="rate-bar-fill" style="width: ${rate || 0}%"></div></div>
            `;
            container.appendChild(div);
        });
    },

    // 진행률 업데이트
    updateProgress() {
        const progress = ((this.currentQuestionIndex) / this.currentQuestions.length) * 100;
        document.getElementById('progressFill').style.width = progress + '%';
    },

    // 문제 네비게이션 업데이트
    updateQuestionNav() {
        const navDiv = document.getElementById('questionNav');
        navDiv.innerHTML = '';

        for (let i = 0; i < this.currentQuestions.length; i++) {
            const btn = document.createElement('button');
            btn.className = 'nav-btn';
            btn.textContent = (i + 1);

            if (i === this.currentQuestionIndex) {
                btn.classList.add('current');
            } else if (this.userAnswers[i] !== null) {
                const isCorrect = this.userAnswers[i] === this.currentQuestions[i].answer;
                btn.classList.add(isCorrect ? 'answered' : 'wrong');
            }

            btn.onclick = () => this.jumpToQuestion(i);
            navDiv.appendChild(btn);
        }
    },

    // 특정 문제로 이동
    jumpToQuestion(index) {
        if (this.isAnswered) return; // 답을 한 상태에서는 점프 불가
        if (this.gameMode === 'speed') return; // 스피드 모드는 순서대로만 푼다
        if (index < 0 || index >= this.currentQuestions.length) return;

        this.currentQuestionIndex = index;
        this.isAnswered = false;
        this.displayQuestion();
    },

    // 선택된 과목 가져오기
    getSelectedSubjects() {
        const checkboxes = document.querySelectorAll('.subject-checkbox:checked');
        return Array.from(checkboxes).map(cb => cb.value);
    },

    // 선택된 문제 개수 가져오기
    getSelectedQuestionCount() {
        const allCount = questionManager.getQuestionCount();
        const selected = document.querySelector('input[name="questionCount"]:checked');

        if (!selected) return 20;
        if (selected.value === 'all') return allCount;
        return parseInt(selected.value);
    }
};
