# 水琴窟プロジェクト - 実装完成度の批判的評価レポート

**評価日**: 2026年1月2日  
**評価方針**: 既存ログや過去の実行結果を参照せず、コードと成果物の現状から厳密に評価

---

## 評価の前提

- 本レポートは「静的レビュー + 成果物の存在確認」のみ
- テスト実行や動作確認は別途実施が必要

---

## システム構成（入力→処理→出力）

### 入力

- 物理パラメータ（気泡半径、水位、振幅、媒質物性）
- 形状情報（SDF、境界マスク、法線ベクトル、水面マスク）
- ソルバ設定（格子サイズ、空間刻み、dt、音速）

### 主要データフロー

1. `generate_minnaert_waveform` → 圧力波形[Pa] + params
2. `compute_minnaert_source_scale` → FDTD注入スケール
3. ループ: `FDTDSolver.update` → `inject_minnaert_source` / `inject_multiple_soft_sources`
4. 境界: `set_boundary_conditions` → `apply_boundary_conditions`（DIF/IBM/rigid）
5. 出力: `get_pressure_at_position` → `listener_pressures` → WAV / `AudioStream.push_pressure_sample`

---

## 整合性レビュー（コードベース）

### 致命的

- `demo_phase4_end_to_end.py` の `set_boundary_conditions` が引数順の誤りで実行時エラーになる構造。`water_mask` に `normal_vectors` が渡る。キーワード引数必須。
- Minnaertの媒質物性が「伝播媒質」と混同されており、気泡が水中で生じる前提と矛盾。`medium_density` を空気にすると周波数や減衰が空気物性で計算される。

### 重大

- `compute_minnaert_source_scale` が `medium_density` を使わないため、圧力→ソース項変換の密度依存が明確でない。圧力生成との物理整合性が曖昧。
- `use_rigid` は `use_dif/use_ibm` と併用不可。水面を剛体境界にする場合は `water_mask` を使う必要があるが、現行デモでは `water_mask` が生成されない。
- 水→空気の透過係数で波形をスケールした上で、空気領域に剛体境界の水面を置き、かつソース位置がその面上にあるため、透過モデルと境界条件が二重化して音圧/反射が不整合。`demo_phase4_end_to_end.py` (line 130, 176, 256), `cuda_iwb_solver.cu` (line 1016)
- `pybind_fdtd.cpp` で `std::vector<uint8_t>` を `bool*` へ `reinterpret_cast` しており、型/アライメント前提に依存する。

### 注意

- `apply_rigid_boundary_kernel` は近傍コピー/平均で dp/dn=0 を近似しており、曲面では物理精度が落ちる可能性。
- `AudioStream` は `pressure_ptr_handle` がソルバ寿命に依存。AudioStreamが先に止まらないと参照が不正化する。

---

## 成果物の存在確認

- `build/Release/geometry_module.cp310-win_amd64.pyd`
- `build/Release/fdtd_module.cp310-win_amd64.pyd`
- `build/Release/audio_module.cp310-win_amd64.pyd`

---

## テスト状況（ログ不使用）

- テスト群は実装済みだが、本レビューでは過去ログを参照しないため実行結果は未記載。

---

## 修正優先度（最短ルート）

1. `set_boundary_conditions` をキーワード引数に修正し、`water_mask/normal_vectors/sdf_grid` を正しく渡す。
2. Minnaertの「気泡媒質（液体）」と「伝播媒質（空気）」を分離できる設計に変更。
3. `compute_minnaert_source_scale` の物理式を明文化し、必要なら密度・音速を含めて補正。
4. `water_mask` 生成のパスを用意し、水面は剛体境界として分離。
