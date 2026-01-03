# NaN問題の詳細分析レポート

**分析日**: 2025年1月1日  
**問題**: `test_full_pipeline`でNaNが発生

---

## 問題の概要

### 検出された問題
- **最初のNaN検出**: ステップ39
- **NaN発生位置**: 境界ノード（最初の10個すべてが境界ノード）
- **最終的なNaN数**: 238,328 / 262,144 (90.91%)
- **NaNの分布**:
  - 境界ノード: 4,652個（すべての境界ノード）
  - 内部ノード: 233,676個（境界から伝播）

### 問題の特徴
1. NaNは境界ノードで最初に発生
2. その後、内部ノードに急速に伝播
3. 最終的にはほぼすべてのグリッドポイントがNaNになる

---

## 原因の分析

### 1. フィルタ係数のインデックス範囲の問題

**問題箇所**: `cuda_boundary_conditions.cu`の`apply_boundary_conditions_kernel`

```cuda
for (int delay = 1; delay <= filter_order; delay++) {
    int state_idx = state_base + (delay - 1);
    if (delay < filter_order + 1 && filter_b[delay] != 0.0f) {
        output += filter_b[delay] * filter_state_x[state_idx];
    }
    if (delay < filter_order + 1 && filter_a[delay] != 0.0f) {
        output -= filter_a[delay] * filter_state_y[state_idx];
    }
}
```

**問題点**:
- `filter_order = 2`の場合、`filter_b`と`filter_a`の配列サイズは`filter_order + 1 = 3`（インデックス0, 1, 2）
- ループは`delay = 1, 2`で実行される
- `filter_b[delay]`は`filter_b[1]`と`filter_b[2]`にアクセスする
- これは正しいが、`filter_b[0]`は既に`output = filter_b[0] * input;`で使用されている

**潜在的な問題**:
- フィルタ係数の配列サイズが正しくない可能性
- 状態変数のインデックス計算に問題がある可能性

### 2. 状態変数の更新ロジックの問題

**問題箇所**: 状態変数のシフト処理

```cuda
if (filter_order > 1) {
    for (int delay = filter_order - 1; delay > 0; delay--) {
        int state_idx_old = state_base + (delay - 1);
        int state_idx_new = state_base + delay;
        if (state_idx_new < (nx * ny * nz * filter_order)) {
            filter_state_x[state_idx_new] = filter_state_x[state_idx_old];
            filter_state_y[state_idx_new] = filter_state_y[state_idx_old];
        }
    }
}
filter_state_x[state_base] = input;
filter_state_y[state_base] = output;
```

**問題点**:
- `filter_order = 2`の場合、`delay = 1`のみループが実行される
- `state_idx_old = state_base + 0`、`state_idx_new = state_base + 1`
- これは正しいが、状態変数のインデックス範囲が正しくない可能性

### 3. 圧力勾配の計算の問題

**問題箇所**: 境界ノードでの圧力勾配計算

境界ノードでは、隣接ノードが境界ノードである可能性があり、その場合、圧力勾配の計算が不正確になる可能性があります。

### 4. フィルタの安定性の問題

**検証結果**:
- フィルタは安定と判定されている（`filter_info['is_stable'] = True`）
- しかし、実際の実行時に不安定になる可能性がある

---

## 検証結果の詳細

### Phase 1: Minnaert波形
- ✅ 正常: NaNなし
- 波形範囲: [-0.993179, 0.996418]

### Phase 2: 幾何形状
- ✅ 正常: NaNなし
- SDF範囲: [-0.150000, 0.404256]
- 境界ノード数: 4,652
- 法線ベクトル: すべて正規化済み（長さ=1.0）

### Phase 3.1: IIRフィルタ設計
- ✅ 正常: NaNなし
- フィルタ係数:
  - `filter_b = [0.31727449, -0.50466053, 0.4512435]`
  - `filter_a = [1.0, 0.22260361, -0.77735263]`
- フィルタ安定性: True

### Phase 3.2-3.3: FDTDソルバー
- ✅ CFL条件: 0.714583 (< 1.0) - 正常
- ⚠️ ステップ39でNaN発生

---

## 推測される根本原因

### 最も可能性が高い原因

1. **フィルタ係数の配列サイズの不一致**
   - `filter_order = 2`の場合、`filter_b`と`filter_a`は3要素（インデックス0, 1, 2）である必要がある
   - しかし、実際の配列サイズが異なる可能性がある

2. **状態変数のインデックス範囲外アクセス**
   - 状態変数の配列サイズは`grid_size * filter_order`
   - しかし、インデックス計算で範囲外アクセスが発生している可能性がある

3. **境界ノードでの圧力勾配計算の不正確性**
   - 境界ノードの隣接ノードが境界ノードである場合、圧力勾配の計算が不正確になる
   - これにより、フィルタへの入力が異常値になり、NaNが発生する可能性がある

4. **フィルタの数値的不安定性**
   - フィルタは理論的には安定だが、実際の実行時に数値誤差により不安定になる可能性がある
   - 特に、状態変数の更新時に数値誤差が蓄積される可能性がある

---

## 推奨される修正方法

### 1. フィルタ係数の配列サイズの確認

```python
# フィルタ係数の配列サイズを確認
assert len(filter_b) == filter_order + 1, f"filter_b size mismatch: {len(filter_b)} != {filter_order + 1}"
assert len(filter_a) == filter_order + 1, f"filter_a size mismatch: {len(filter_a)} != {filter_order + 1}"
```

### 2. 状態変数のインデックス範囲チェックの追加

```cuda
// 状態変数のインデックス範囲チェック
int state_base = idx * filter_order;
if (state_base + filter_order - 1 >= (nx * ny * nz * filter_order)) {
    return;  // 範囲外アクセスを防ぐ
}
```

### 3. 境界ノードでの圧力勾配計算の改善

境界ノードの隣接ノードが境界ノードである場合、内部ノードを使用して勾配を計算する必要があります。

### 4. フィルタの数値的安定性の改善

- 状態変数の更新時に、NaNやInfのチェックを追加
- フィルタの出力が異常値になった場合、前の値を保持する

### 5. デバッグ情報の追加

境界条件の適用時に、以下の情報をログに出力：
- フィルタへの入力値
- フィルタの出力値
- 状態変数の値
- 圧力勾配の値

---

## 次のステップ

1. **フィルタ係数の配列サイズを確認**
   - `set_boundary_conditions`でフィルタ係数のサイズを検証

2. **状態変数のインデックス範囲チェックを追加**
   - CUDAカーネルに範囲チェックを追加

3. **境界ノードでの圧力勾配計算を改善**
   - 内部ノードを使用して勾配を計算するロジックを追加

4. **フィルタの数値的安定性を改善**
   - NaN/Infチェックを追加

5. **テストケースの追加**
   - より小さなグリッドサイズでテスト
   - より単純な境界形状でテスト

---

## 結論

NaN問題の根本原因は、**境界条件の適用（特にDIF）における数値的不安定性**である可能性が高いです。具体的には：

1. フィルタ係数の配列サイズの不一致
2. 状態変数のインデックス範囲外アクセス
3. 境界ノードでの圧力勾配計算の不正確性
4. フィルタの数値的不安定性

これらの問題を修正することで、NaN問題を解決できる可能性が高いです。

