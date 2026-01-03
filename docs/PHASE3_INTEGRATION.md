# Phase 3: FDTDソルバー統合ガイド

## 概要

Phase 3では、Phase 1（物理モデル）とPhase 2（幾何学処理）で生成されたデータを使用して、FDTDソルバーによる音響伝搬シミュレーションを実行します。

## 実装完了項目

### ✅ Task 3.1: Biot理論とIIRフィルタ設計
- **ファイル**: `src/fdtd/biot_filter_design.py`
- Biot理論による多孔質セラミックスの特性計算
- IIRフィルタ係数の最適化
- テスト: `tests/fdtd/test_biot_filter_design.py`

### ✅ Task 3.2: 27点IWBスキームのCUDA実装
- **ファイル**: 
  - `src/fdtd/cuda_iwb_solver.cu`
  - `src/fdtd/fdtd_solver.h`
- 27点ステンシルによる高精度音波伝搬
- CUDAメモリ管理
- テスト: ビルド後にC++テストを実装

### ✅ Task 3.3: 境界条件処理（DIF + IBM）
- **ファイル**: `src/fdtd/cuda_boundary_conditions.cu`
- DIF（デジタル・インピーダンス・フィルタ）の実装
- IBM（埋め込み境界法）の実装（Phase 2と統合可能）
- FDTDSolverクラスへの統合

## 使用方法

### 1. Biot理論によるフィルタ設計（Python）

```python
from src.fdtd.biot_filter_design import (
    BiotParameters,
    design_impedance_filter,
    get_default_ceramic_params
)

# Biotパラメータの設定
params = get_default_ceramic_params()

# IIRフィルタ係数の最適化
b, a, info = design_impedance_filter(
    params,
    filter_order=4,
    frequency_range=(100.0, 10000.0),
    num_frequencies=1000
)

print(f"MSE: {info['mse_db']:.2f} dB")
print(f"安定性: {info['is_stable']}")
```

### 2. Phase 2のSDF/IBMデータの取得（Python）

```python
import geometry_module
import numpy as np

# SDF生成（Phase 2）
grid_size = (64, 64, 64)
grid_spacing = (0.01, 0.01, 0.01)  # 1cm
grid_origin = (0.0, 0.0, 0.0)

# 球面SDFの例
center = (0.32, 0.32, 0.32)
radius = 0.15
sdf_grid = geometry_module.generate_sphere_sdf(
    center, radius, grid_size, grid_spacing, grid_origin
)

# IBM境界分類
boundary_result = geometry_module.classify_boundary_nodes(
    sdf_grid, grid_size, grid_spacing
)
boundary_mask = boundary_result['boundary_mask']
normal_vectors = boundary_result['normal_vectors']
```

### 3. FDTDソルバーの初期化（C++）

```cpp
#include "fdtd/fdtd_solver.h"
#include <vector>

// グリッドパラメータ
int nx = 64, ny = 64, nz = 64;
float dx = 0.01f, dy = 0.01f, dz = 0.01f;  // 1cm
float dt = 1.0e-5f;  // タイムステップ
float sound_speed = 343.0f;  // 空気の音速 [m/s]

// ソルバーの作成
FDTDSolver solver(nx, ny, nz, dx, dy, dz, dt, sound_speed);

// 境界条件の設定（Phase 2のデータを使用）
std::vector<bool> boundary_mask(nx * ny * nz);
// ... boundary_maskをPhase 2のデータで初期化 ...

std::vector<float> normal_vectors(nx * ny * nz * 3);
// ... normal_vectorsをPhase 2のデータで初期化 ...

// IIRフィルタ係数（Phase 3.1で設計）
std::vector<float> filter_b = {1.0, -0.5, 0.2};  // 例
std::vector<float> filter_a = {1.0, -0.3, 0.1};  // 例

solver.set_boundary_conditions(
    boundary_mask.data(),
    normal_vectors.data(),
    filter_b.data(),
    filter_a.data(),
    2,  // filter_order
    true,  // use_dif
    true   // use_ibm
);
```

### 4. シミュレーションの実行

```cpp
// ソフトソースの注入（Phase 1のMinnaert波形を使用）
float source_value = 1.0f;  // 例
solver.inject_source(32, 32, 32, source_value);

// または、ガウス分布のソース
solver.inject_source_gaussian(32, 32, 32, source_value, 2.0f);

// タイムステップの更新
for (int step = 0; step < num_steps; ++step) {
    solver.update();
    
    // 必要に応じて圧力場を取得
    if (step % 100 == 0) {
        std::vector<float> pressure(nx * ny * nz);
        solver.get_pressure(pressure.data());
        // ... 可視化や保存 ...
    }
}
```

## Phase 2とPhase 3の統合

### データフロー

```
Phase 1: 物理モデル
  ↓
  Minnaert波形（音源信号）

Phase 2: 幾何学処理
  ↓
  SDFグリッド
  ↓
  境界マスク + 法線ベクトル

Phase 3.1: Biot理論
  ↓
  IIRフィルタ係数（DIF用）

Phase 3.2-3.3: FDTDソルバー
  ↓
  音響伝搬シミュレーション
  ↓
  圧力場（時間発展）
```

### PythonからC++へのデータ転送

Phase 2のPythonバインディングで生成されたデータを、C++のFDTDSolverに渡すには：

1. **NumPy配列をC++のstd::vectorに変換**
   ```python
   import numpy as np
   
   # NumPy配列を連続メモリとして取得
   boundary_mask_np = np.array(boundary_mask, dtype=np.bool_)
   boundary_mask_flat = boundary_mask_np.flatten()
   
   # ポインタを取得（C++バインディングが必要）
   boundary_mask_ptr = boundary_mask_flat.ctypes.data_as(ctypes.POINTER(ctypes.c_bool))
   ```

2. **C++バインディングの作成（将来の拡張）**
   - pybind11を使用してFDTDSolverクラスをPythonにバインディング
   - NumPy配列との自動変換を実装

## 検証項目

### 物理的妥当性
- [ ] 分散誤差（等方性）: 誤差 < 0.2%
- [ ] 壁面反射係数: MSE < -30dB
- [ ] フィルタ安定性: 発散なし

### パフォーマンス
- [ ] スループット: > 1000 MCells/sec（最適化後）
- [ ] メモリ帯域効率: > 80%
- [ ] 占有率: > 50%

### 統合テスト
- [ ] Phase 1 + Phase 3: 音源注入の動作確認
- [ ] Phase 2 + Phase 3: 境界条件の動作確認
- [ ] Phase 1 + Phase 2 + Phase 3: エンドツーエンドテスト

## 次のステップ（Phase 4）

Phase 4では以下を実装します：
- ソフトソース注入の改善（Phase 1のMinnaert波形の統合）
- リスナー収音とPortAudio出力
- リアルタイムストリーミング
- エンドツーエンド統合テスト

## 注意事項

### メモリ管理
- CUDAメモリの割り当て・解放を適切に行う
- 境界条件データは大きなメモリを消費する可能性がある

### パフォーマンス最適化
- 現在の実装は基本的な最適化のみ
- 2.5Dブロッキング、レジスタシャッフルなどの高度な最適化は将来の拡張

### Phase 2との統合
- 現在のIBM実装は簡易版
- Phase 2の完全なSDF/IBMデータを使用する場合は、カーネルを拡張する必要がある

