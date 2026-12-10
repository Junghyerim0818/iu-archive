# papercraft (vendored)

홈 화면의 종이 팝업 장면에 쓰는 라이브러리예요. 출처: https://github.com/xikhar/papercraft (커밋 `30e9aaf`, MIT 라이선스, `LICENSE` 참고)

- `lib/`, `harness.js`, `examples/countryside.js`: 원본 그대로 (수정하지 않음). 스킬 안내대로 하네스는 고치지 않고 장면만 직접 작성
  (`examples/countryside.js`는 나무/덤불/벤치 모양과 칠하기 함수를 빌려 쓰려고 포함)
- `home-scene.js`: 이 사이트의 장면 (직접 작성)
- three.js r187 은 `THREE_MODULE_URL` 설정(기본 jsDelivr)으로 불러와요
