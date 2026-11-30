# 브라우저 점검 (v11.8, Playwright)

AppTest로 볼 수 없는 화면 동작(흐린 잔상 요소, 상태 패널 실시간 갱신, 실제 가로 스크롤 폭, 마크다운 렌더링,
화면 조작 직후 멈춤 판정)을 실제 Streamlit 서버 + 브라우저로 확인한다. 네트워크 대신 tests/conftest.py의 가짜 시장을 쓴다.

```bash
# 1) 가짜 시장으로 앱 실행 (FAKE_DELAY: 종목당 지연 초, FAKE_N: 종목 수, appdir/에 ticker_cache.csv 생성됨)
FAKE_DELAY=0.02 ./run_server.sh 8612 ../../streamlit_app.py
# 2) 점검 (node + playwright 필요)
node observe.js 8612 label         # 스캔 2회: 진행 숫자·패널·흐린 잔상(stale) 개수 기록
node ui_check.js 8612              # 1280px·390px: 별표/취소선, 표 가로 스크롤, 지표 잘림
FAKE_DELAY=1.5 ./run_server.sh 8614 ../../streamlit_app.py && node slider_mid.js 8614 label   # 스캔 중 슬라이더 조작
FAKE_DELAY=5 FAKE_N=12 ./run_server.sh 8615 ../../streamlit_app.py && node slow_resume.js 8615  # 대기 표시 → 멈춤 → 재개 → 완료
```
