// iu-archive / static / papercraft / home-scene.js — 홈 화면의 종이 팝업 장면 (three.js + papercraft 하네스)
//
// PAPER SPEC
// BRIEF    밤의 종이 정원 사진전: 아카이브에 올라온 사진들이 폴라로이드 카드로 정원 길을 따라 일어선다.
// SUBJECT  가운데 광장 뒤에 선 가장 큰 폴라로이드 (오늘의 사진), 길 양옆으로 나머지 사진들.
// STOCK    따뜻한 크림 카드지, 폴라로이드는 흰 테두리 + 라일락 마스킹테이프.
// PALETTE  낮 색으로 칠하고 밤 조명으로 비춘다 (look: 밤은 조명, 인쇄 색은 그대로).
//          잔디 #b7bd9a(배경, 가장 옅고 탁하게) / 자갈길 #ece0c6 / 라일락 #9d7cc6 #b89ad8 #7c5fae / 잎 #5f7f55 #7b9a63
//          크림 #f4ecdc / 금빛 등불 #ffd27a / 코랄 #d9775f / 나무 #8a5a3c / 잉크 #2e2236
// LIGHT    night: 옅은 푸른 달빛 키라이트(옆에서), 등불마다 따뜻한 빛 웅덩이, 사진은 스스로 살짝 빛남.
// LENS     위에서 50도로 내려다보는 매크로 틸트시프트, 가운데 광장에 초점, 먼 줄과 가까운 줄은 흐림.
// FORMAT   웹 페이지 배경(창 크기 그대로), 사이트의 검은 배경으로 비네트가 녹아듦.
// GROUND   화면 밖까지 이어지는 잔디 종이, 찢은 종이 자갈길이 아래에서 위로 굽이치며 광장을 지난다.
// LAYOUT   광장(주인공 사진) → 길 양옆 사진 6장 → 등불 → 라일락 나무/꽃덤불 무리 → 먼 언덕.
// MOTION   경첩만: 처음엔 모두 납작, 가까운 것부터 차례로 일어섬. 바람에 나무가 살짝 흔들림.
// LIFE     반딧불이(빛나는 점), 라일락 꽃잎 몇 장이 떨어짐.
// TYPES    폴라로이드(imageCard), 등불 기둥, 라일락 나무(십자 카드), 꽃덤불(겹 카드), 벤치, 언덕 돛.
// SOUND    종이 소리는 사용자가 화면을 누른 뒤에만 (브라우저 정책), 첫 펼침은 무음.
// BANNED   책 가장자리, 회색 그림자, 반짝이는 재질, 글자 간판, 아이유 얼굴을 그린 그림(사진만 사용).
// QA       사진이 밤에도 또렷한가 / 바닥 끝이 안 보이는가 / 빌드 1.5초 안팎 / 콘솔 오류 없음.
import * as P2 from 'papercraft/lib/paperkit-2d.js';
import { layeredCard, imageCard } from 'papercraft/lib/paperkit-3d.js';
import * as EX from 'papercraft/examples/countryside.js';
import { createLife } from 'papercraft/lib/paper-life.js';
import { createHarness, MOODS } from 'papercraft/harness.js';

const C = {
  ground: '#b7bd9a', wash: '#a8b28c', washB: '#c4c6a3', path: '#ece0c6', plaza: '#e4d5b6',
  lilacA: '#9d7cc6', lilacB: '#b89ad8', lilacC: '#7c5fae', leaf: '#5f7f55', leafB: '#7b9a63', pine: '#4f6a4c',
  trunk: '#6e4a36', cream: '#f4ecdc', gold: '#e3b04b', lantern: '#ffd27a', coral: '#d9775f', wood: '#8a5a3c',
  ink: '#2e2236', hill: '#8a9e86', hillB: '#a4b298', stone: '#b5aa98',
};

// 이 사이트의 밤: 기본 night 보다 안개를 덜 깔아 사진이 보이게, 비네트는 사이트 배경(거의 검정)으로
const NIGHT = {
  ...MOODS.night, ki: 1.9, si: 0.95, lamp: 5.5,
  post: { ...MOODS.night.post, haze: '#151b3e', hazeStart: 30, hazeEnd: 90, hazeAmount: 0.55, vignette: 0.32, vignetteColor: '#06070d', exposure: 1.02 },
};

const pathX = (z) => Math.sin(z * 0.11 + 0.5) * 4.2 + Math.sin(z * 0.23 + 1.7) * 1.4;
const PLAZA = { x: pathX(-7), z: -7, r: 5.4 };

/** 폴라로이드 한 장: 흰 테두리, 사진(꽉 채우기), 라일락 테이프. 사진이 없으면 라일락 빛 'IU' 카드. */
function polaroidCanvas(img, seed) {
  const W = 512, B = 34, PH = W - B * 2, H = B + PH + 118, TAPE = 30;
  const c = document.createElement('canvas'); c.width = W; c.height = H + TAPE;
  const g = c.getContext('2d'), r = P2.rng(seed);
  g.translate(0, TAPE);
  g.fillStyle = C.cream; g.fillRect(0, 0, W, H);
  g.fillStyle = 'rgba(120,96,70,0.08)'; for (let i = 0; i < 260; i++) g.fillRect(r() * W, r() * H, 2, 2);   // 종이 결
  if (img) {
    const sw = img.naturalWidth || img.width, sh = img.naturalHeight || img.height, k = Math.max(PH / sw, PH / sh);
    const dw = sw * k, dh = sh * k;
    g.save(); g.beginPath(); g.rect(B, B, PH, PH); g.clip();
    g.drawImage(img, B + (PH - dw) / 2, B + (PH - dh) / 2, dw, dh); g.restore();
  } else {
    const gr = g.createLinearGradient(0, B, 0, B + PH); gr.addColorStop(0, C.lilacB); gr.addColorStop(1, C.lilacC);
    g.fillStyle = gr; g.fillRect(B, B, PH, PH);
    g.fillStyle = 'rgba(255,248,236,0.92)'; g.font = `700 ${PH * 0.34}px Georgia, serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.fillText('IU', W / 2, B + PH / 2);
  }
  g.strokeStyle = 'rgba(46,34,54,0.18)'; g.lineWidth = 2; g.strokeRect(B, B, PH, PH);
  // 아래 여백의 작은 하트 낙서 (코랄)
  g.fillStyle = C.coral; const hx = W - B - 34 - r() * 40, hy = B + PH + 58, s = 13;
  g.beginPath(); g.moveTo(hx, hy + s * 0.9); g.bezierCurveTo(hx - s * 1.6, hy - s * 0.2, hx - s * 0.6, hy - s * 1.3, hx, hy - s * 0.35);
  g.bezierCurveTo(hx + s * 0.6, hy - s * 1.3, hx + s * 1.6, hy - s * 0.2, hx, hy + s * 0.9); g.fill();
  // 마스킹테이프: 카드 위로 비죽 나온 반투명 라일락 띠
  g.setTransform(1, 0, 0, 1, 0, 0);
  g.save(); g.translate(W / 2 + (r() - 0.5) * 60, TAPE + 6); g.rotate((r() - 0.5) * 0.25);
  g.fillStyle = 'rgba(184,154,216,0.88)'; g.fillRect(-62, -26, 124, 46);
  g.fillStyle = 'rgba(255,255,255,0.18)'; for (let i = -56; i < 62; i += 14) g.fillRect(i, -26, 5, 46);
  g.restore();
  // 빛나는 부분: 사진 칸만 (밤에도 사진이 또렷하게)
  const glow = document.createElement('canvas'); glow.width = c.width; glow.height = c.height;
  const gg = glow.getContext('2d'); gg.fillStyle = '#000'; gg.fillRect(0, 0, glow.width, glow.height);
  gg.fillStyle = '#3a3a3a'; gg.fillRect(0, TAPE, W, H);
  gg.fillStyle = '#9a9a9a'; gg.fillRect(B, B + TAPE, PH, PH);
  return { canvas: c, glow };
}

const loadImage = (src) => new Promise((resolve) => {
  if (!src) { resolve(null); return; }
  const img = new Image(); img.decoding = 'async';
  img.onload = () => (img.decode ? img.decode().catch(() => {}) : Promise.resolve()).then(() => resolve(img));
  img.onerror = () => resolve(null);
  img.src = src;
});

/**
 * 장면을 만든다. photos: 썸네일 주소 목록 (같은 출처: 캔버스가 오염되지 않아야 함).
 * 만든 뒤 canvas 를 돌려주고, 펼침은 open() 으로 시작한다.
 */
export async function mountHomeScene({ photos = [], canvasClass = 'paper-home-canvas' } = {}) {
  const images = (await Promise.all(photos.slice(0, 7).map(loadImage))).filter(Boolean);

  const H = createHarness({
    ground: C.ground, stock: '#f6efe0', autoOpen: false, mood: 'night', moods: { ...MOODS, night: NIGHT },
    view: { pitch: 50, dist: 52, target: [PLAZA.x - 0.5, 1.6, -12.5] },
    bounds: { x0: -44, x1: 44, z0: -46, z1: 26 },
    lens: { focusBand: 0.34, maxBlur: 14 },
  });
  H.renderer.domElement.classList.add(canvasClass);
  H.renderer.domElement.setAttribute('aria-hidden', 'true');

  // ---- 1. 바닥: 잔디 물감, 찢은 종이 자갈길, 광장, 풀 무늬 ---------------------------------------------------
  const plazaPts = (k) => Array.from({ length: 36 }, (_, i) => { const a = i / 36 * Math.PI * 2, w = 1 + 0.05 * Math.sin(a * 3 + 0.4); return [PLAZA.x + Math.cos(a) * PLAZA.r * k * w, PLAZA.z + Math.sin(a) * PLAZA.r * 0.82 * k * w]; });
  H.printGround(({ g, ppu, X, Z, rnd, washes, torn, band, ribbon, drifts }) => {
    washes([C.wash, C.wash, C.washB, C.washB, '#b3b892']);
    torn(band(pathX, (z) => 1.6 + Math.sin(z * 0.45) * 0.14), P2.shade(C.path, -0.08));
    torn(band(pathX, (z) => 1.3 + Math.sin(z * 0.5 + 1) * 0.12), C.path);
    ribbon(pathX, 0.6, P2.rgba('#fbf3df', 0.5), undefined, undefined, 0.2);
    torn(plazaPts(1.08), P2.shade(C.plaza, -0.1)); torn(plazaPts(1.0), C.plaza);
    // 광장 바닥돌: 동심원 고리
    g.strokeStyle = P2.rgba(P2.shade(C.plaza, -0.28), 0.5); g.lineWidth = 0.08 * ppu;
    for (const k of [0.35, 0.62, 0.86]) { g.beginPath(); g.ellipse(X(PLAZA.x), Z(PLAZA.z), PLAZA.r * k * ppu, PLAZA.r * 0.82 * k * ppu, 0, 0, 7); g.stroke(); }
    for (let k = 0, n = Math.round(16 * (H.bounds.z1 - H.bounds.z0)); k < n; k++) {   // 자갈
      const z = H.bounds.z0 + rnd() * (H.bounds.z1 - H.bounds.z0), x = pathX(z) + (rnd() - 0.5) * 2.4, rr = (0.05 + rnd() * 0.06) * ppu;
      g.fillStyle = rnd() < 0.6 ? P2.rgba(P2.shade(C.path, -0.3), 0.55) : P2.rgba('#fff6e2', 0.7);
      g.beginPath(); g.ellipse(X(x), Z(z), rr * 1.3, rr, rnd() * 3, 0, 7); g.fill();
    }
    for (const sd of [-1, 1]) ribbon((z) => pathX(z) + sd * 1.75, 0.34, P2.rgba(P2.shade(C.leaf, -0.1), 0.25), undefined, undefined, 0.15);
    drifts((x, y) => {
      if (rnd() < 0.72) { g.strokeStyle = P2.rgba(rnd() < 0.5 ? '#6f8458' : '#8f9e66', 0.7); g.lineWidth = 1.5; g.beginPath(); g.moveTo(x, y); g.lineTo(x + (rnd() - 0.5) * 3, y - 5 - rnd() * 5); g.stroke(); }
      else { g.fillStyle = rnd() < 0.6 ? C.lilacB : '#f3e6c8'; for (let q = 0; q < 5; q++) { const t = q / 5 * 6.283; g.beginPath(); g.arc(x + Math.cos(t) * 2.1, y + Math.sin(t) * 2.1, 1.5, 0, 7); g.fill(); } }
    });
  });

  // ---- 2. 조각들 -------------------------------------------------------------------------------------------------
  let rnd = P2.rng(77);
  const between = (a, b) => a + rnd() * (b - a);
  const mound = (w, h, lobes = 7, depth = 0.18) => P2.shape.mound(rnd, { w, h, lobes, depth });
  const peak = (w, h, lean = 0.15) => { const p = [[w / 2, 0]]; for (let i = 1; i < 28; i++) { const t = i / 28, x = w / 2 - t * w, k = Math.min(1, Math.abs(x / (w / 2) - lean)); p.push([x, h * (1 - Math.pow(k, 1.7)) * (0.95 + 0.05 * Math.sin(t * 11))]); } p.push([-w / 2, 0]); return p; };
  const D = P2.draw2;
  const LILACS = [C.lilacA, C.lilacB, C.lilacC];
  const K = {
    lilacTree: () => { const h = between(7, 9.5), w = h * between(0.74, 0.84); return [P2.roughen(EX.shape.tree(rnd, { w, h, lobes: 7 + Math.floor(rnd() * 3), canopy: 0.74, trunk: 0.26 }), rnd), EX.paintTree({ leaf: LILACS[Math.floor(rnd() * 3)], trunk: C.trunk, ink: C.ink }, { trunkTop: 0.24 })]; },
    greenTree: () => { const h = between(7, 9), w = h * 0.8; return [P2.roughen(EX.shape.tree(rnd, { w, h, lobes: 8, canopy: 0.76, trunk: 0.26 }), rnd), EX.paintTree({ leaf: rnd() < 0.5 ? C.leaf : C.leafB, trunk: C.trunk, ink: C.ink }, { trunkTop: 0.24 })]; },
    pine: () => { const h = between(8, 10.5); return [P2.roughen(EX.shape.pine(rnd, { w: h * 0.58, h }), rnd), EX.paintPine({ leaf: C.pine, trunk: C.trunk, ink: C.ink })]; },
    flowers: () => [P2.roughen(mound(5.5, 2.0, 11, 0.25), rnd), EX.paintBush({ leaf: '#6f8f5a' }, { bands: 0, flowers: true, motifs: false })],
    tuft: () => [P2.shape.mound(rnd, { w: 3.2, h: 2.2, lobes: 7, depth: 0.42 }), EX.paintBush({ leaf: '#8f9c5c' }, { bands: 2, flowers: false, motifs: false })],
    rock: () => { const w = between(3.2, 4.4); return [P2.roughen(mound(w, w * 0.55, 4, 0.1), rnd), EX.paintRock({ stone: C.stone, ink: C.ink })]; },
    bench: () => [EX.props.bench(2.0), EX.paintWood({ wood: C.wood })],
    lamp: () => [P2.fromDrawing((g) => { D.rect(g, -0.07, 0, 0.14, 2.3); D.rect(g, -0.24, 2.2, 0.48, 0.55, 0.06); D.poly(g, [[-0.32, 2.72], [0, 3.0], [0.32, 2.72]]); D.rect(g, -0.25, 0, 0.5, 0.14); }, { w: 0.72, h: 3.05, name: 'lamp' }),
      (P) => { const { box, g } = P; P.fill('#3e2c3c'); P.draw(() => { g.fillStyle = C.lantern; g.fillRect(box.x0 + box.w * 0.22, box.y0 + box.h * 0.74, box.w * 0.56, box.h * 0.13); });
        P.glow((gc) => gc.fillRect(box.x0 + box.w * 0.22, box.y0 + box.h * 0.74, box.w * 0.56, box.h * 0.13)); P.innerShade('#140a14', { alpha: 0.4, blurPx: 4 }); }],
    hill: (k, col) => [P2.roughen(peak(11 - k * 1.6, 8 - k * 1.8), rnd), EX.paintHill({ ground: P2.shade(col, -0.16 + k * 0.12), accent: '#f3e6c8', ink: C.ink })],
  };
  function bushStack(x, z, { scale = 1, yaw = null } = {}) {
    const w = between(5, 7), col = rnd() < 0.5 ? C.leaf : C.lilacC, inner = P2.mix(col, col === C.leaf ? '#efdcae' : '#f1d9f0', 0.5);
    const node = layeredCard([
      { pts: P2.roughen(mound(w, w * 0.42, 6, 0.2), rnd), paint: EX.paintBush({ leaf: P2.shade(col, -0.1) }, { bands: 0, motifs: false, grass: false }) },
      { pts: P2.roughen(mound(w * 0.74, w * 0.3, 5, 0.14), rnd), paint: EX.paintBush({ leaf: inner, stem: P2.shade(col, -0.35) }, { bands: 0, flowers: col === C.leaf }), z: 0.4 },
    ], H.cardOpts(x, z, scale));
    return H.popup(null, null, { node, height: w * 0.42, x, z, yaw: yaw ?? 0, scale, sway: 0.5 });
  }

  // 자리 관리: 길, 광장, 사진 근처는 비워 둔다
  const pathDist = (x, z) => { let d = 1e9; for (let s = -5; s <= 5; s += 0.25) d = Math.min(d, Math.hypot(x - pathX(z + s), s)); return d; };
  const keepOut = [], mark = (x, z, r) => keepOut.push([x, z, r]);
  const free = (x, z, m = 0) => pathDist(x, z) > 1.9 + m && Math.hypot(x - PLAZA.x, (z - PLAZA.z) / 0.82) > PLAZA.r + 0.6 + m && keepOut.every(([hx, hz, r]) => Math.hypot(x - hx, z - hz) > r + m);
  const flowerBeds = [];

  // ---- 3. 사진들: 광장 뒤 주인공 한 장 + 길 양옆 ----------------------------------------------------------------
  const SLOTS = [
    { x: PLAZA.x, z: PLAZA.z - 2.6, h: 7.2 },
    { x: PLAZA.x - 9.5, z: -6.5, h: 5.2, side: -1 }, { x: PLAZA.x + 9.5, z: -6, h: 5.2, side: 1 },
    { x: pathX(-19) - 6.5, z: -19, h: 5.0, side: -1 }, { x: pathX(-21) + 13, z: -21, h: 5.0, side: 1 },
    { x: PLAZA.x - 17, z: -14, h: 4.6, side: -1 }, { x: PLAZA.x + 17, z: -13, h: 4.6, side: 1 },
  ];
  const photoCards = [];
  SLOTS.forEach((s, i) => {
    // 사진이 3장 이상이면 모자란 자리는 돌려 쓰고, 그보다 적으면 빈 자리는 'IU' 카드로
    const img = images[i] ?? (images.length >= 3 ? images[i % images.length] : null);
    const { x, z } = s;
    const { canvas, glow } = polaroidCanvas(img, 900 + i);
    const card = imageCard(canvas, { height: s.h, paper: H.paper, rim: 0.05, glow, glowColor: '#fff8ee', glowIntensity: 0.28, maxPx: 640 });
    const yaw = s.side ? -s.side * 0.28 : 0;
    const hnd = H.popup(null, null, { node: card, height: s.h, x, z, yaw, sway: 0.08 });
    photoCards.push(hnd); mark(x, z, s.h * 0.45 + 1);
    // 사진 앞 작은 꽃덤불
    if (i > 0) { const fx = x - (s.side || 1) * 1.6, fz = z + 1.2; H.popup(...K.flowers(), { x: fx, z: fz, scale: 0.55, sway: 0.5 }); flowerBeds.push([fx, fz]); }
  });

  // ---- 4. 등불, 벤치, 랜드마크 ------------------------------------------------------------------------------------
  const lampHandles = [];
  for (const [z, sd, off] of [[-1.5, -1, 2.6], [-12.5, -1, 4.2], [-12.5, 1, 4.2], [-24, 1, 2.3], [-30, -1, 2.3]]) {
    const x = (z === -12.5 ? PLAZA.x : pathX(z)) + sd * off;
    const h = H.popup(...K.lamp(), { x, z, scale: 1.35 }); H.glowing(h.group); lampHandles.push(h);
    H.lamp(x, 4.2, z + 0.4, 0.75, 10); mark(x, z, 1);
  }
  { const z = PLAZA.z + 0.5; for (const sd of [-1, 1]) { const x = PLAZA.x + sd * (PLAZA.r + 1.2); H.popup(...K.bench(), { x, z, yaw: sd * 0.5 }); mark(x, z, 2); } }
  for (const [x, z] of [[PLAZA.x - 3.4, PLAZA.z - 2.2], [PLAZA.x + 3.4, PLAZA.z - 2.0]]) { bushStack(x, z, { scale: 0.7 }); mark(x, z, 1.8); }
  // 먼 언덕: 평행한 돛 세 장씩
  for (const [hx, hz, col] of [[-24, -36, C.hill], [4, -40, C.hillB], [28, -35, C.hill]]) { for (let k = 0; k < 3; k++) H.popup(...K.hill(k, col), { x: hx + (k - 1) * 0.9, z: hz + k * 1.4, yaw: 0 }); mark(hx, hz + 1.4, 6.5); }

  // ---- 5. 채우기: 화면에 보이는 곳만 (나무 / 무리 / 빈터) ------------------------------------------------------------
  const cellSeed = (gx, gz, salt) => (Math.imul(Math.round(gx * 10), 73856093) ^ Math.imul(Math.round(gz * 10), 19349663) ^ Math.imul(salt, 83492791)) >>> 0;
  rnd = P2.rng(202);
  const ph = [rnd() * 6.28, rnd() * 6.28, rnd() * 6.28];
  const lush = (x, z) => 0.5 + 0.26 * Math.sin(x * 0.13 + ph[0]) * Math.sin(z * 0.15 + ph[1]) + 0.18 * Math.sin(x * 0.2 + z * 0.14 + ph[2]);
  const trees = [], placed = [];
  const treePrints = { lilac: [], green: [] };
  for (let i = 0; i < 4; i++) { const [p, paint] = K.lilacTree(); treePrints.lilac.push([p, H.printed(p, paint, { cross: true })]); }
  for (let i = 0; i < 2; i++) { const [p, paint] = K.greenTree(); treePrints.green.push([p, H.printed(p, paint, { cross: true })]); }
  const smallPrints = ['tuft', 'flowers', 'tuft', 'rock'].map((k) => { const [p, paint] = K[k](); return [k, p, H.printed(p, paint)]; });
  for (let gz = -40; gz <= 18; gz += 3.3) for (let gx = -40; gx <= 40; gx += 3.3) {
    rnd = P2.rng(cellSeed(gx, gz, 19));
    const x = gx + (rnd() - 0.5) * 2.6, z = gz + (rnd() - 0.5) * 2.6, l = lush(x, z);
    if (!H.inFrame(x, z, 0.12, 4) || l < 0.3 || placed.some(([px, pz]) => Math.hypot(x - px, z - pz) < 3.1)) continue;
    if (l > 0.52 && free(x, z, 1.6) && trees.every(([tx, tz]) => Math.hypot(x - tx, z - tz) > 5)) {
      placed.push([x, z]); trees.push([x, z]);
      const r = rnd(), set = r < 0.6 ? treePrints.lilac : r < 0.85 ? treePrints.green : null;
      if (set) { const [p, mat] = set[Math.floor(rnd() * set.length)]; H.popup(p, null, { x, z, cross: true, sway: 0.8, scale: 0.85 + rnd() * 0.3, materials: mat }); }
      else H.popup(...K.pine(), { x, z, cross: true, sway: 0.5, res: 0.75 });
    } else if (free(x, z, 0.8)) {
      placed.push([x, z]);
      if (rnd() < 0.45) bushStack(x, z, { scale: 0.8 + rnd() * 0.3, yaw: (rnd() - 0.5) * 0.4 });
      const n = 2 + Math.floor(rnd() * 2);
      for (let k = 0; k < n; k++) {
        const [kind, p, mat] = smallPrints[Math.floor(rnd() * smallPrints.length)], px = x + (rnd() - 0.5) * 3.2, pz = z + 0.8 + rnd() * 1.6;
        if (!free(px, pz, 0.2)) continue;
        H.popup(p, null, { x: px, z: pz, scale: 0.6 + rnd() * 0.3, yaw: (rnd() - 0.5) * 0.6, sway: kind === 'rock' ? 0 : 0.6, materials: mat });
        if (kind === 'flowers') flowerBeds.push([px, pz]);
      }
    }
  }
  // 화면 아래 가장자리를 덮는 크고 흐린 조각 (미니어처 느낌)
  rnd = P2.rng(303);
  for (const [sx, dz, s, kind] of [[-1.0, 5.5, 1.9, 'tree'], [-0.45, 7, 1.6, 'bush'], [1.0, 6.5, 2.0, 'tree'], [0.5, 8, 1.5, 'bush']]) {
    const p = H.groundAt(sx, -1); if (!p) continue;
    const x = p.x, z = p.z + dz;
    if (kind === 'bush') bushStack(x, z, { scale: s });
    else { const [pp, mat] = treePrints.lilac[Math.floor(rnd() * treePrints.lilac.length)]; H.popup(pp, null, { x, z, cross: true, scale: s, sway: 0.6, materials: mat, effects: 0 }); }
  }

  // ---- 6. 살아있는 밤: 반딧불이, 떨어지는 라일락 꽃잎 --------------------------------------------------------------
  const life = createLife({ scene: H.scene, camera: H.camera, heroHeight: H.heroHeight, seed: 23, wind: [0.9, 0.3] });
  life.flyers({ count: 26, colors: ['#fff4b8', '#ffe07a', '#f6ffd0'], glow: 1.2, size: 0.07, anchors: flowerBeds.slice(0, 12), roam: 2.6, height: [0.6, 3.2], day: 0, night: 1 });
  life.fallers({ count: 26, cut: 'petal', colors: [C.lilacB, C.lilacA, '#e7d8f4'], size: [0.18, 0.26], land: 8 });
  life.setNight(1);
  life.reset(H.target);
  H.onStep((t, dt) => life.update(dt, H.target));
  H.onRestart(() => life.reset(H.target));

  H.start();
  return {
    H, canvas: H.renderer.domElement, buildMs: window.__papercraft?.buildMs,
    open: (delay = 0.05) => H.cue((window.__papercraft?.time || 0) + delay, () => H.setOpen(true)),
    pause: () => window.__papercraft?.step(0),
    resume: () => window.__papercraft?.resume(),
  };
}
