# 数据表结构（实测字段）

> 取自 `index.html` 的 `PLAN / CORRIDORS / WINGS_1F / WINGS_2F / SPINE_1F / EXTRA_1F / STAIR`。
> 这是**真实在跑的 schema**，不是推测。新楼照此结构填，渲染代码不用改。

## 1. 全局参数

```js
const PLAN = {
  name: 'B 教学楼',
  wallThickness: 0.40,   // 唯一真值：内墙 + 外墙统一
  wallHeight: 3.6,       // 净高 = 层高 - 楼板
  floorHeight: 3.7,      // 层高（含楼板）
  doorWidth: 1.1,        // 单扇
  doorHeight: 2.5,       // 教室门
  floors: [ { id:'1F', tag:'教学 · 实验' }, /* … */ ]
};
PLAN.outerThickness = PLAN.wallThickness;   // 兼容字段，恒等于上面那个，别单独改
```

**关键约定：房间坐标 = 墙中心线。** 墙以边界线为轴向两侧各伸 `wallThickness/2`。因此改墙厚时房间与走廊位置一律不动（`L448-453`）。

## 2. 房间表：按「翼 / 排」组织

一层按楼体分翼（左楼/右楼），每翼分 `north` / `south` 两排，每排给统一进深 `depth`，排内房间按 `w` 依次累加排布。

```js
const WINGS_1F = [
  { id: 'A', depth: 7.5,
    north: [
      { id:'男厕', name:'男厕', w:2.35, d:5.20, zAbs:0, kind:'wc',
        doors:[{ at:4.00, w:1.1, style:'gray', side:'E' }] },   // 东墙开门
      { id:'133', name:'133',  w:6.0,  d:7.5,  zAbs:0, kind:'util', doors:[ /* … */ ] },
      /* … 同排继续 */
    ],
    south: [ /* … */ ] },
  { id: 'B', depth: 10.8, north:[ /* … */ ], south:[ /* … */ ] }
];
```

### 字段

| 字段 | 类型 | 必填 | 说明 |
|---|---|---|---|
| `id` | string | ✓ | 房号（`133`）或中文名（`男厕`） |
| `name` | string | ✓ | 房名；`kind:'util'` 时常留空 |
| `w` | number | ✓ | 沿排布方向的宽度（米） |
| `d` | number | ✓ | 进深（米）；通常取该排 `depth`，个别房间单独给 |
| `zAbs` | number | | 该排的绝对 z 起点，成排排布时用来定基线 |
| `kind` | enum | ✓ | `room` / `wc` / `stair` / `util` / `lobby` / `void` |
| `doors` | array | 可空 | 见下 |
| `whiteSkirt` | bool | | 是否白色墙裙；安全出口等特殊房间给 `false` |
| `edge` | number | | 楼梯边距覆盖值，默认 0.20 |

`kind` 语义：**`lobby` 不建房**（门厅只铺地）；**`void` 是空档**（什么都不建）；`stair` 由楼梯构造函数接管；`wc` 走厕所模板。

### doors

| 字段 | 说明 |
|---|---|
| `at` | 门中心距该墙**起点**的米数（北/南墙从房间 `x` 起算，东/西墙从房间 `z` 起算） |
| `w` | 洞宽；单扇 1.1，双扇按实测给，`< 0.65` 视为不可通行 |
| `side` | `N` / `E` / `S` / `W` —— **在哪面墙开门**，不是朝哪开 |
| `style` | `single` / `double`（带亮窗）、`singlePlain` / `doublePlain`（无亮窗）、`glass`、`gray`、`frame` |

**共享墙两侧可各登记一次同一门**，`splitByDoors` 会去重取较宽者。这是允许的写法，不要手动删一侧。

## 3. 走廊表

```js
const CORRIDORS = [
  { id:'A',  x:0,    z:7.5,  w:47.1,   d:1.9 },
  { id:'B',  x:69.9, z:-0.4, w:32.581, d:6.0, fx:71.703, fw:30.778 },  // fx/fw 覆盖铺砖范围
  { id:'AC', x:38.55,z:9.5,  w:1.85,   d:34.4 },
];
```

`x/z/w/d` 是走廊矩形；`fx/fw` 是**铺砖自己的起铺位与宽**，用于「墙外那截悬空砖不画」这类情况。缺省时等于 `x/w`。

## 4. 楼梯

```js
const STAIR = {
  totalSteps: 22, tread: 0.28, landD: 1.20,
  gap: 0.16, railH: 0.92, beamH: 0.30, slabT: 0.05
};
```

单部楼梯在房间表里以 `kind:'stair'` 占位，几何由 `addStaircase(r, H, withDown, maxK)` / `addStaircaseRot`（横向旋转双跑）/ `addSpecialStair`（三跑 L 形）生成。
特殊梯额外给 `edge`（如安全出口梯 `edge: 0.005`）。

## 5. 派生表（不乱加字段）

| 表 | 作用 |
|---|---|
| `ROOM_NAME_BY_FLOOR` | 按层覆盖房名（1F 与 2F 同名房不同名时用） |
| `ROOM_PAIR_BY_FLOOR` | 一间房两个号（216A/216B） |
| `room2F` map | 一层房号 → 二层房间的映射，供克隆层查几何 |

## 6. 从图纸到表的三步换算

1. **定基准**：选一个原点（如「左楼西北内角」），后续所有坐标相对它；
2. **定比例**：图上量到像素 → 用至少一间已知尺寸房间定标（如 `107` 进深 7.5m）得出 `m/px`，全楼统一；
3. **成排累加**：一排房间从该排起点依次加 `w`，进深取该排 `depth`；**不要逐间写绝对坐标**，否则改一间宽度整排错位。

> 思源楼做法：`m/px = 0.0307`（斜拍照片推导，误差 ±2%），排内宽度全部是累加值，排合计校验（如 47.10m 不变）。

## 7. 数据完整性自检（建模前跑一遍）

- [ ] 每排 `Σw` = 该排起点的已知总长
- [ ] 每个 `doors[].side` 对应的墙确实存在（只有 `N` 墙才能有 `side:'N'` 的门）
- [ ] `at + w/2 ≤ 房间该方向长度`，否则门开在墙外
- [ ] `kind:'lobby'` / `'void'` 没有被误建成房间
- [ ] 共享墙两侧门坐标一致（差 < 0.01）
- [ ] 所有 `id` 唯一，且 2F 起的房号首位 = 层号
