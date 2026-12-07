# 核心算法片段（可直接移植）

> 从 `index.html` 抽出的最小可用版本，去掉了思源楼专属补丁，保留骨架。
> 换楼时改数据即可，这几段逻辑基本不用动。

## S1 墙体去重 + 门洞切分（M3 的实现）

```js
/* 房间矩形 → 四条边；共享墙只登记一次 */
function collectWalls(rooms, wallT){
  const map = new Map();          // key: axis|fixed|from|to → wall
  const push = (axis, fixed, from, to) => {
    const k = `${axis}|${fixed.toFixed(3)}|${from.toFixed(3)}|${to.toFixed(3)}`;
    if (!map.has(k)) map.set(k, { axis, fixed, from, to, doors: [] });
    return map.get(k);
  };
  for (const r of rooms){
    const { x, z, w, d } = r;
    const N = push('x', z,     x, x + w);   // 北墙：沿 x 走
    const S = push('x', z + d, x, x + w);   // 南墙
    const W = push('z', x,     z, z + d);   // 西墙：沿 z 走
    const E = push('z', x + w, z, z + d);   // 东墙
    for (const dr of (r.doors || [])){
      /* at = 门中心距该墙起点的米数（北/南墙从 x 算，东/西墙从 z 算） */
      const host = { N, S, W, E }[dr.side];
      if (!host) continue;
      const p = (host.axis === 'x' ? x : z) + dr.at;
      /* 洞口去重：共享墙两侧可能登记同一门，取较宽者 */
      const dup = host.doors.find(h => Math.abs(h.p - p) < 0.01);
      if (dup) { dup.w = Math.max(dup.w, dr.w); continue; }
      host.doors.push({ p, w: dr.w, style: dr.style });
    }
  }
  return [...map.values()];
}

/* 一段墙按门洞切成 [实墙段 spans] + [洞口 holes] */
function splitByDoors(min, max, doors, wallT){
  const spans = [], holes = [];
  const list = [...doors].sort((a, b) => a.p - b.p);
  let cursor = min + wallT / 2;              // ★ 相邻两墙各占 T/2，避免墙垛重叠
  const end = max - wallT / 2;
  for (const d of list){
    const a = d.p - d.w / 2, b = d.p + d.w / 2;
    if (b <= cursor + 1e-3) continue;        // 洞口落在墙垛里 → 丢弃
    if (a > cursor + 0.06) spans.push([cursor, a]);
    cursor = Math.max(cursor, b);
    holes.push({ p: d.p, w: d.w, style: d.style });
  }
  if (cursor < end - 0.06) spans.push([cursor, end]);
  return { spans, holes };
}
```

落成 Mesh：

```js
/* 实墙段 → 到顶的盒；洞口上方补门楣 */
for (const [a, b] of spans){
  const w = b - a, cx = (a + b) / 2;
  const box = new THREE.Mesh(new THREE.BoxGeometry(
    axis === 'x' ? w : wallT, wallH, axis === 'x' ? wallT : w), MAT.wall);
  box.position.set(axis === 'x' ? cx : fixed, wallH / 2, axis === 'x' ? fixed : cx);
  g.add(box);
  wallBoxes.push(axis === 'x'
    ? { minX: a, maxX: b, minZ: fixed - wallT/2, maxZ: fixed + wallT/2 }
    : { minX: fixed - wallT/2, maxX: fixed + wallT/2, minZ: a, maxZ: b });
}
for (const h of holes){                     // 门楣
  const lintelH = wallH - doorH;
  const mesh = new THREE.Mesh(new THREE.BoxGeometry(
    axis === 'x' ? h.w : wallT, lintelH, axis === 'x' ? wallT : h.w), MAT.wall);
  mesh.position.set(axis === 'x' ? h.p : fixed, doorH + lintelH/2,
                    axis === 'x' ? fixed : h.p);
  g.add(mesh);
}
```

## S2 脚踏标高 groundY（M5 的核心，最易出错）

```js
function groundY(x, z, feet){
  const stepUp = 0.30;                       // 一次只能迈一级
  let h = -Infinity;
  /* ① 精确踏步：每级踏面一个纯数据盒，取「够得到」的最高一级 */
  for (const s of stepColliders){
    if (x < s.x0 || x > s.x1 || z < s.z0 || z > s.z1) continue;
    if (s.y > feet + stepUp) continue;       // 高于抬脚高度 → 不是这一级
    if (s.y > h) h = s.y;                    // 上下两跑重叠时取脚下那层，不是头顶那层
  }
  if (h !== -Infinity) return h;
  /* ② 兜底：连续斜面 */
  for (const rp of stairRamps){
    if (x < rp.x0 || x > rp.x1 || z < rp.z0 || z > rp.z1) continue;
    const t = rp.axis === 'x'
      ? (x - rp.x0) / Math.max(1e-6, rp.x1 - rp.x0)
      : (z - rp.z0) / Math.max(1e-6, rp.z1 - rp.z0);
    const y = rp.h0 + (rp.h1 - rp.h0) * t;
    if (y > feet + 0.45) continue;
    if (y > h) h = y;
  }
  return h === -Infinity ? 0 : h;
}
```

**两条铁律**：
1. `feet` 必须传当前脚下高度，不能省 —— 否则上层平台会把人判成下层梯面，**一走就掉层**；
2. 结构板（到达平台）的正上方要单独加判定，且**限定楼层**，否则 3F/4F 的人被按回 2F。

## S3 房号按层重写首位（M6）

```js
function shownId(baseId, standFloor){
  if (standFloor === 0) return baseId;                    // 1F 用原图房号
  return /^\d{3}$/.test(baseId)
    ? String(standFloor + 1) + baseId.slice(1)            // 2xx → 3xx → 4xx
    : baseId;                                              // 中文房名不动
}
```

上层标签位置直接沿用下层的 `lx/lz`，只改 y：

```js
label.y = 2.85 + wallH * (n - 1);       // n = 2/3/4
```

## S4 楼层克隆（M7）

```js
/* 布局完全相同的上层：克隆组 + 抬 y + 不走重复建模 */
function cloneToUpper(srcGroup, n){
  const g = srcGroup.clone(true);
  g.position.y = wallH * (n - 1);
  return g;
}
/* 差异点用补丁函数逐个处理，一个函数一个已知差异 —— 不要回头改克隆源 */
```

克隆后必须重新生成的东西（容易漏）：

- 标签（房号文字要换首位，不能沿用克隆体的 DOM）
- 碰撞盒（`wallBoxes` 的 `minFeet/maxFeet` 要跟着抬，否则上层墙不挡人）
- 踏步碰撞体（`stepColliders` 的 `y` 加 `n*wallH`）
- 梯井洞口（上层天花板要开洞）

## S5 环境兜底（M10）

```html
<meta http-equiv="Cache-Control" content="no-store, no-cache, must-revalidate" />
<script>
  window.__errs = [];
  window.addEventListener('error', e =>
    window.__errs.push(String(e.message) + ' @' + (e.lineno || '')));
</script>
<script>
/* file:// 直开也能跑：动态注入 importmap，必须在任何 module script 之前 */
(function () {
  var isFile = location.protocol === 'file:';
  var cfg = { imports: { three: isFile
    ? 'https://cdn.jsdelivr.net/npm/three@0.160.0/build/three.module.js'
    : './lib/three.module.js' } };
  document.write('<scr' + 'ipt type="importmap">' + JSON.stringify(cfg) + '</scr' + 'ipt>');
})();
</script>
```

## S6 碰撞滑动（AABB + 分轴）

```js
function moveWithCollision(px, pz, dx, dz, radius){
  const hit = (x, z) => wallBoxes.some(b =>
    x > b.minX - radius && x < b.maxX + radius &&
    z > b.minZ - radius && z < b.maxZ + radius &&
    (b.minFeet == null || feet >= b.minFeet - 0.4) &&
    (b.maxFeet == null || feet <= b.maxFeet));
  let nx = px, nz = pz;
  if (!hit(px + dx, pz)) nx = px + dx;      // 分轴试走 → 贴墙自动滑
  if (!hit(nx, pz + dz)) nz = pz + dz;
  return [nx, nz];
}
```
