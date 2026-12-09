# ✏️ 손글씨 인식 프로그램

AI를 사용한 간단하고 정확한 손글씨(0~9 숫자) 인식 프로그램입니다.

## 결과

0~9 손글씨 숫자를 인식하는 프로그램. 데스크톱 버전(`desktop_version/`)과 웹 버전(`web_version/`, 브라우저 캔버스 + Flask)이 있습니다. 웹 버전은 코드와 오프라인 테스트까지 완료했고, **모델 학습과 실제 인식 정확도 확인은 사용자가 직접 실행**해야 합니다.

## AI를 어떻게 썼는지

Claude Code로 폴더 분리, 웹 버전(서버·전처리·화면), 공통 `CLAUDE.md`(날짜·시간 주석, 코드 영어/화면 한국어 규칙)를 만들었습니다. 테스트는 가짜 모델로 오프라인에서 돌리며, 코드를 일부러 망가뜨려 테스트가 실제로 잡는지도 확인했습니다. 모델 학습은 AI가 실행하지 않았습니다.

## 기술 스택

Python, TensorFlow/Keras(CNN), MNIST, Flask, Pillow, NumPy

## 실행 방법

- 데스크톱: `desktop_version\run.bat` 또는 `python desktop_version/handwriting_recognition.py`
- 웹: 아래 "웹 버전" 절의 순서(가상환경 → `train_model.py` → `app.py` → http://127.0.0.1:5002)

## 테스트 방법

`web_version`에서 `.venv\Scripts\python -m unittest test_app -v` (33개, 학습·TensorFlow·네트워크 불필요).

## 스크린샷

아직 캡처가 없습니다. 둘 위치: `handwriting-recognition/handwriting-recognition-main/screenshots/`. 캡처 목록은 [SCREENSHOTS.md](../../SCREENSHOTS.md)를 보세요.

## 상세 설명 (기존 내용)

### 🌟 특징

- **AI 기반**: TensorFlow/Keras CNN 모델 사용
- **높은 정확도**: MNIST 데이터셋으로 훈련됨
- **사용 간편**: 배치 파일 클릭 한 번으로 실행
- **자동 설치**: 필요한 라이브러리 자동 설치
- **직관적 UI**: tkinter 기반 사용하기 쉬운 인터페이스

### 📋 요구사항

- Python 3.7 이상
- Windows/Mac/Linux

### 📁 폴더 구조

| 폴더 | 내용 |
|---|---|
| `desktop_version/` | tkinter 데스크톱 앱 (`handwriting_recognition.py`, `run.bat`) |
| `web_version/` | 브라우저 캔버스 + 로컬 Flask 서버 (아래 "웹 버전" 참고) |
| `CLAUDE.md` | 두 버전에 공통인 작업 규칙 (폴더마다 `CLAUDE.md`가 더 있음) |

### 🚀 실행 방법 (데스크톱 버전)

#### Windows
1. `desktop_version/run.bat` 파일 **더블클릭**
2. 모델 훈련 완료 대기 (약 **1-2분**)

#### Mac/Linux
```bash
bash run.sh
```

### 📦 설치 방법 (수동)

```bash
pip install tensorflow pillow numpy
python desktop_version/handwriting_recognition.py
```

### 🌐 웹 버전

브라우저 캔버스에 숫자를 그리고 [인식하기 (Recognize)] / [지우기 (Clear)]로 결과와 신뢰도를 봅니다. 서버는 로컬(`127.0.0.1:5002`)에서만 열립니다.

```bash
cd web_version
python -m venv .venv
.venv\Scripts\pip install -r requirements-model.txt   # flask, numpy, pillow, tensorflow
.venv\Scripts\python train_model.py                   # 처음 한 번, 몇 분. models/mnist_cnn.keras 생성
.venv\Scripts\python app.py                           # http://127.0.0.1:5002
```

- 모델 파일이 없으면 화면에 "먼저 `python train_model.py`로 학습해 주세요"라고 안내합니다.
- 학습한 모델 파일과 MNIST 데이터는 `.gitignore`에 있어 커밋되지 않습니다.
- 오프라인 테스트(학습·TensorFlow 불필요): `.venv\Scripts\pip install -r requirements.txt` 후 `.venv\Scripts\python -m unittest test_app -v`
- 전처리는 글씨 영역을 잘라 20px로 맞춘 뒤 무게중심을 28x28 중앙에 두는 MNIST 방식이라, 캔버스 한쪽에 작게 그려도 인식됩니다.

### 💡 사용 방법

1. 프로그램 실행
2. 흰색 영역에 **0~9 숫자** 그리기
3. **"인식하기"** 버튼 클릭
4. 인식된 숫자와 정확도 확인

### 🛠️ 기술 스택

- **Framework**: TensorFlow/Keras
- **GUI**: tkinter
- **이미지 처리**: PIL (Pillow)
- **데이터**: MNIST

### 📊 모델 구조

- Conv2D 레이어 (32, 64 필터)
- MaxPooling2D 레이어
- Dense 레이어 (128 유닛) - 개선됨
- Dropout (0.5)
- Softmax 활성화 함수

### 🎯 정확도

- **훈련 정확도**: ~99%
- **테스트 정확도**: ~98%

### ✨ 최신 개선사항 (v2.0)

- ✅ 모델 훈련 강화 (epochs: 3 → 10)
- ✅ Dense 레이어 확대 (64 → 128)
- ✅ Canvas 이미지 처리 정확화
- ✅ 모든 숫자(0-9) 인식률 개선
- ✅ 이미지 정규화 최적화

### 📝 라이선스

MIT License

### 👨‍💻 개발자

Created on 2026-09-28

---

**문제가 있으신가요?** GitHub Issues에서 보고해주세요!
