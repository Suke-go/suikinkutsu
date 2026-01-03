# 水琴窟物理計算合成システム

日本庭園の装飾技法である**水琴窟**の音響を、物理法則に基づいてリアルタイムで合成するシステムです。

## プロジェクト概要

詳細は [docs/overview.md](docs/overview.md) を参照してください。

## 開発環境

- **推奨環境**: Windows ネイティブ または WSL2 Ubuntu 24.04
- **GPU**: NVIDIA GeForce RTX 4060 (Compute Capability 8.9)
- **CUDA**: CUDA Toolkit 12.x
- **Python**: 3.8以上

## セットアップ

### 1. 依存関係のインストール（uv使用）

```bash
# uvがインストールされていない場合
# Windows: powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
# Linux/Mac: curl -LsSf https://astral.sh/uv/install.sh | sh

# 依存関係のインストール
uv sync

# 開発依存関係も含める場合
uv sync --dev
```

### 2. プロジェクト構造

```
suikinkutsu/
├── src/
│   ├── physics/      # モジュール1: 物理演算エンジン
│   ├── geometry/     # モジュール2: 幾何学処理
│   ├── fdtd/         # モジュール3: FDTDソルバー
│   └── audio/        # モジュール4: PortAudio統合
├── tests/            # 単体テスト
├── docs/             # ドキュメント
└── requirements.txt
```

## 実行方法

### Phase 1: 物理モデルのテストとデモ

```bash
# デモスクリプトの実行（可視化付き）
uv run python demo_phase1.py

# すべてのテストを実行
uv run pytest tests/physics/ -v

# 個別のテスト実行
uv run python src/physics/drop_physics.py
uv run python src/physics/regime_detection.py
uv run python src/physics/minnaert_source.py
```

### Phase 2: 幾何学処理のビルドとデモ

```bash
# 1. ビルド（初回のみ）
mkdir build
cd build
cmake ..
cmake --build . --config Release

# 2. Pythonパスの設定
# Windows PowerShell:
$env:PYTHONPATH="$PWD\build;$env:PYTHONPATH"
# Linux/WSL2:
export PYTHONPATH=$PWD/build:$PYTHONPATH

# 3. デモスクリプトの実行（プロジェクトルートから）
cd ..
uv run python demo_phase2.py

# 4. テストの実行
uv run pytest tests/geometry/test_geometry_integration.py -v
```

**デモで生成されるファイル**:
- `regime_map_demo.png`: レジームマップの可視化
- `minnaert_waveforms_demo.png`: Minnaert波形の可視化
- `end_to_end_demo.png`: エンドツーエンド結果
- `minnaert_bubble_*.wav`: 個別の気泡音（WAVファイル）
- `end_to_end_combined.wav`: 合成波形（WAVファイル）

**サンプル音声生成**:
```bash
# より多様なサンプル音声を生成
uv run python generate_sample_audio.py
```

## 開発状況

- [x] Phase 0: プロジェクトセットアップ
- [x] Phase 1: 物理モデルの実装 ✅
  - [x] Task 1.1: 衝突物理パラメータ算出
  - [x] Task 1.2: レジーム判定と気泡パラメータ予測
  - [x] Task 1.3: Minnaert波形生成
  - [x] 統合テスト（14テストすべてパス）
- [x] Phase 2: 幾何学処理の実装 ✅
  - [x] Task 2.1: ビルドシステムと依存関係のセットアップ
  - [x] Task 2.2: SDF生成モジュールの実装
  - [x] Task 2.3: IBM境界ノード分類モジュールの実装
  - [x] Task 2.4: Pythonバインディングと統合テスト
- [ ] Phase 3: FDTDソルバーの実装
- [ ] Phase 4: 統合と最適化

## ドキュメント

- [概要](docs/overview.md)
- [実装計画](docs/implementationplan.md)
- [ライブラリ選定](docs/library_selection.md)
- [ライブラリ管理戦略](docs/library_management_strategy.md)

## ライセンス

（ライセンス情報を追加）

