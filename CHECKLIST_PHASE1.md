# Phase 1 確認チェックリスト

## ✅ 確認できること

### 1. デモスクリプトの実行

```bash
uv run python demo_phase1.py
```

このスクリプトで以下を確認できます：

#### デモ1: 衝突物理パラメータの計算
- 異なる水滴サイズ・落下高さでの衝突速度、ウェーバー数、フルード数の計算結果
- 物理的に妥当な値が出力されることを確認

#### デモ2: レジームマップの可視化
- **生成ファイル**: `regime_map_demo.png`
- 気泡生成領域（緑色の領域）の可視化
- 境界線（下限・上限）の表示
- テストケースのプロット（気泡生成あり/なしの判定）

#### デモ3: Minnaert波形の可視化
- **生成ファイル**: `minnaert_waveforms_demo.png`
- 異なる気泡サイズ・水位での波形
- Minnaert周波数と減衰特性の表示
- 波形の減衰エンベロープの確認

#### デモ4: エンドツーエンド
- **生成ファイル**: `end_to_end_demo.png`（気泡生成があった場合）
- 複数の水滴による気泡音の合成
- 水滴パラメータから音源波形までの一連の流れ

### 2. 個別モジュールの実行

```bash
# Task 1.1: 衝突物理パラメータ
uv run python src/physics/drop_physics.py

# Task 1.2: レジーム判定
uv run python src/physics/regime_detection.py

# Task 1.3: Minnaert波形生成
uv run python src/physics/minnaert_source.py
```

### 3. テストの実行

```bash
# すべてのテスト（14テスト）
uv run pytest tests/physics/ -v

# 個別のテスト
uv run pytest tests/physics/test_drop_physics.py -v
uv run pytest tests/physics/test_regime_detection.py -v
uv run pytest tests/physics/test_minnaert_source.py -v
uv run pytest tests/physics/test_integration.py -v
```

### 4. 生成された可視化ファイルと音声ファイルの確認

以下のファイルが生成されています：

#### 画像ファイル
1. **regime_map_demo.png**
   - レジームマップの可視化
   - 気泡生成領域と境界線
   - テストケースのプロット

2. **minnaert_waveforms_demo.png**
   - 3つの異なる気泡サイズでの波形
   - 周波数と減衰特性の違い

3. **end_to_end_demo.png**
   - エンドツーエンド結果（気泡生成があった場合のみ）

#### 音声ファイル（WAV）
1. **minnaert_bubble_*.wav**
   - 個別の気泡音（デモスクリプトで生成）
   - 異なる気泡サイズでの音声

2. **end_to_end_combined.wav**
   - エンドツーエンド結果の合成波形

3. **generate_sample_audio.pyで生成されるファイル**
   ```bash
   uv run python generate_sample_audio.py
   ```
   - 個別の気泡音サンプル
   - 現実的な水滴落下シーケンス
   - 複数の水滴による連続音

## 📊 確認ポイント

### 物理的妥当性
- [x] 衝突速度が0 < v < 10 m/sの範囲内
- [x] ウェーバー数・フルード数が妥当な範囲内
- [x] Minnaert周波数が理論値と一致（誤差 < 1%）
- [x] 減衰係数が理論値と一致（誤差 < 5%）

### レジームマップ
- [x] レジームマップの境界が正しい
- [x] 気泡生成判定がOguz/Prosperettiマップと一致
- [x] 境界付近のパラメータで適合率100%

### 波形生成
- [x] Minnaert波形が正しく生成される
- [x] 減衰エンベロープが理論値と一致
- [x] 周波数特性が正しい

## 🎯 次のステップ

Phase 1が完了したので、Phase 2（幾何学処理の実装）に進む準備が整いました。

Phase 2では以下を実装します：
- libiglを使用したSDF生成
- IBM境界ノード分類
- 形状精度の検証

