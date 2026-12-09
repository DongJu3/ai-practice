<!-- Created: 2026-12-09 18:50 -->
# CLAUDE.md — web_version

브라우저 캔버스에 숫자를 그리고 로컬 Flask 서버가 MNIST CNN으로 인식합니다. 공통 규칙은 상위 폴더의 `CLAUDE.md`를 따릅니다.

## 규칙

- **모든 코드와 주석은 영어, 화면에 보이는 문구는 한국어.** 이 문서처럼 설명 문서는 한국어.
- 새 파일에는 `Created: 날짜 시간` 주석을 넣는다.
- 서버는 `127.0.0.1`(로컬)에서만 연다. 오류 응답과 로그에는 예외 메시지·경로를 넣지 않는다(예외 종류만).
- TensorFlow는 `model.py`의 함수 안에서만 불러온다. 앱과 테스트는 TensorFlow 없이 동작해야 한다.
- 모델 파일은 `models/mnist_cnn.keras`(커밋 안 함). 없으면 `/predict`는 503과 안내 문구를 돌려준다.

## 구성

| 파일 | 역할 |
|---|---|
| `app.py` | Flask 서버. `GET /`(화면), `GET /status`, `POST /predict` (`{"image": "data:image/png;base64,..."}` → `{digit, confidence, probabilities}`). 포트 5002 |
| `preprocess.py` | PNG 데이터 URL 해석·검증, 전처리(색 반전, 글씨 영역 자르기, 20px로 맞추기, 무게중심을 28x28 중앙에) |
| `model.py` | CNN 정의와 모델 파일 로드 (TensorFlow는 지연 import) |
| `train_model.py` | MNIST 학습 후 `models/mnist_cnn.keras` 저장. **사용자가 직접 실행** |
| `static/index.html` | 캔버스 화면 ([인식하기 (Recognize)] / [지우기 (Clear)]) |
| `test_app.py` | 오프라인 테스트: 전처리 함수와 `/predict` API (가짜 모델) |

## 실행·테스트

```
cd handwriting-recognition\handwriting-recognition-main\web_version
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt            # 테스트용 (flask, numpy, pillow)
.venv\Scripts\python -m unittest test_app -v              # 오프라인 테스트, 학습 불필요

.venv\Scripts\pip install -r requirements-model.txt       # + tensorflow (학습·실제 인식용)
.venv\Scripts\python train_model.py                       # 몇 분 걸림, 모델 파일 생성
.venv\Scripts\python app.py                               # http://127.0.0.1:5002
```
