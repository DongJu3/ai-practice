<!-- Created: 2026-12-09 18:50 -->
# CLAUDE.md — desktop_version

tkinter 데스크톱 앱입니다. 공통 규칙은 상위 폴더의 `CLAUDE.md`를 따릅니다.

## 실행

```
desktop_version\run.bat          # 라이브러리 설치(tensorflow, pillow, numpy) 후 실행. 시작할 때 MNIST를 약 1~2분 학습한다
python desktop_version\handwriting_recognition.py     # 라이브러리가 이미 있을 때
```

## 구성

- `handwriting_recognition.py`: 창 하나. 캔버스에 그리고 [인식하기]/[초기화]. 실행할 때마다 모델을 학습한다(저장하지 않음).
- `run.bat`: 파일 위치로 이동(`cd /d "%~dp0"`)한 뒤 실행하므로 어디서 더블클릭해도 된다.

## 규칙

- 이 폴더의 기존 파일은 동작을 바꾸지 않는다(위치만 옮겼다). 새 파일을 만들면 상위 `CLAUDE.md`의 날짜·시간 주석 규칙을 따른다.
- 웹 버전과 달리 화면 문구와 주석이 한국어다.
