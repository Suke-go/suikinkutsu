# 既存ライブラリ調査と選定結果

## 調査実施日
2025年1月

## 調査方針

本プロジェクトの要件に適合する既存ライブラリを調査し、開発効率向上と実装品質の確保を目的として選定を行いました。特に、Ubuntu/Linux環境で開発されているライブラリが多いため、WSL2環境での互換性も考慮しています。

## 選定ライブラリ詳細

### 1. FDTD/CUDA関連

#### PFFDTD (参考実装)

- **リポジトリ**: https://github.com/bsxfun/pffdtd
- **ライセンス**: MIT
- **環境**: **Ubuntu/Linux専用** (Windowsネイティブでは動作しない)
- **WSL2対応**: WSL2 Ubuntu 24.04環境で動作可能
- **最終更新**: 要確認

**特徴**:
- 3D空間での音響FDTDシミュレーション
- NVIDIA GPU (CUDA) 最適化済み
- 大規模シミュレーション対応（最大30億ノード、250GBメモリ）
- オープンソースで実装が参考になる

**活用方針**:
- ✅ **参考実装として活用**: 27点IWBスキームの実装パターンを参考
- ✅ **メモリアクセス最適化の参考**: 2.5Dブロッキングなどの最適化手法を学習
- ❌ **直接統合はしない**: 本プロジェクトの要件（27点IWB、Biot理論、IBM）に特化した実装が必要
- ⚠️ **環境要件**: WSL2 Ubuntu環境でコードレビュー・学習を実施（Windowsネイティブでは動作しない）

**選定理由**:
- CUDA最適化されたFDTD実装のベストプラクティスを学習できる
- MITライセンスで商用利用可能
- 大規模シミュレーションの実績あり

**注意事項**:
- **Ubuntu/Linux専用**: Windowsネイティブ環境では動作しない
- **WSL2環境での利用推奨**: 参考実装としてコードレビューを行う場合はWSL2 Ubuntuが必要
- 標準的な7点ステンシルベース（27点IWBではない）
- 本プロジェクトの特殊要件（気泡生成、多孔質境界）には対応していない

### 2. 幾何学処理

#### libigl

- **リポジトリ**: https://github.com/libigl/libigl
- **ライセンス**: MPL 2.0 (一部GPL)
- **環境**: クロスプラットフォーム (Windows/Linux/macOS)

**特徴**:
- 幾何学処理ライブラリ（SDF機能含む）
- Eigenベースの軽量設計
- CMake統合が容易
- 豊富なドキュメントとサンプル

**本プロジェクトでの用途**:
- 回転体からのSDF生成
- 法線ベクトル計算
- 境界セルの分類

**選定理由**:
- 軽量で統合しやすい
- アクティブなメンテナンス
- クロスプラットフォーム対応

#### Eigen

- **リポジトリ**: https://gitlab.com/libeigen/eigen
- **ライセンス**: MPL 2.0
- **環境**: ヘッダーのみ（クロスプラットフォーム）

**特徴**:
- ヘッダーのみの線形代数ライブラリ
- 高速な行列演算
- libiglの依存関係としても必要

**本プロジェクトでの用途**:
- 幾何学計算（ベクトル、行列演算）
- SDF計算の基盤
- フィルタ係数最適化の数値計算

**選定理由**:
- ヘッダーのみで軽量
- 広く使われており信頼性が高い
- 本プロジェクトの要件に十分

### 3. 数値計算・最適化

#### SciPy (既に使用予定)

**用途**: Python側の数値計算、IIRフィルタ係数最適化

**機能**:
- `scipy.optimize.minimize`: 非線形最適化
- `scipy.signal.invfreqz`: IIRフィルタ設計
- `scipy.signal.freqz`: 周波数応答解析

**選定理由**: 標準的なPython科学計算ライブラリ、十分な機能

### 4. 多孔質媒体・Biot理論

#### 既存ライブラリなし (自前実装が必要)

**調査結果**:
- Biot理論の実装例は学術論文ベースが多く、オープンソースライブラリは見つからず
- 建築音響シミュレーションの商用ソフトウェア（Odeon, CATT-Acoustic等）は存在するが、オープンソースではない

**対応方針**:
- 実装計画のTask 3.1に従い、SciPyを用いて自前実装
- Biot理論の数式を直接実装（文献3を参照）

### 5. CUDAユーティリティ

#### Thrust (CUDA Toolkit標準)

- **提供元**: NVIDIA (CUDA Toolkitに含まれる)
- **ライセンス**: Apache 2.0

**用途**: 
- 並列アルゴリズム（reduce, scan等）
- 必要に応じて使用

**選定理由**: CUDA Toolkit標準、追加依存関係なし

#### CUB (CUDA Toolkit標準)

- **提供元**: NVIDIA (CUDA Toolkitに含まれる)
- **ライセンス**: BSD

**用途**:
- ブロックレベルのプリミティブ
- 共有メモリ管理の最適化

**選定理由**: CUDA Toolkit標準、高性能なプリミティブ

### 6. オーディオ処理

#### PortAudio (既に選定済み)

- **リポジトリ**: https://github.com/PortAudio/portaudio
- **ライセンス**: MIT
- **環境**: クロスプラットフォーム

**選定理由**:
- 既存環境あり
- クロスプラットフォーム対応
- 十分な機能とドキュメント

## ライブラリ選定マトリックス

| カテゴリ | ライブラリ | 用途 | 統合方法 | 優先度 |
|---------|-----------|------|---------|--------|
| FDTD参考 | PFFDTD | 参考実装 | コードレビュー・学習用 | 高 |
| 幾何学処理 | libigl | SDF生成 | CMake統合 | 高 |
| 線形代数 | Eigen | 数値計算基盤 | CMake統合（libigl依存） | 必須 |
| 数値計算 | SciPy | Python最適化 | pip install | 必須 |
| CUDA | Thrust/CUB | CUDAユーティリティ | CUDA Toolkit標準 | 中 |
| オーディオ | PortAudio | オーディオI/O | CMake統合 | 必須 |

## 統合アーキテクチャ

```
プロジェクトルート
├── external/          # サブモジュール（統合するライブラリ）
│   ├── libigl/       # Git submodule (クロスプラットフォーム)
│   └── eigen/        # Git submodule (クロスプラットフォーム)
├── reference/        # 参考実装（WSL2環境でのみ使用、Git管理外）
│   └── pffdtd/       # 手動クローン（.gitignoreに追加）
├── src/
│   ├── physics/      # モジュール1: 物理演算エンジン
│   ├── geometry/     # モジュール2: 幾何学処理（libigl使用）
│   ├── fdtd/         # モジュール3: FDTDソルバー（CUDA）
│   └── audio/        # モジュール4: PortAudio統合
└── CMakeLists.txt
```

**ライブラリ管理方針**:
- **Submodule管理**: 実際にプロジェクトに統合するライブラリ（libigl, Eigen）
- **参考実装**: PFFDTDはWSL2環境でのみ手動管理（.gitignoreに追加）
- **システムライブラリ**: PortAudioはfind_packageで検出（既存環境を活用）

## セットアップ手順

### 1. 統合ライブラリのSubmodule追加（Windows/WSL2両環境で実施）

```bash
# 実際にプロジェクトに統合するライブラリ（クロスプラットフォーム）
git submodule add https://github.com/libigl/libigl.git external/libigl
git submodule add https://gitlab.com/libeigen/eigen.git external/eigen
```

### 2. PFFDTDの手動クローン（WSL2 Ubuntu環境でのみ実施）

```bash
# WSL2 Ubuntu環境で実行
mkdir -p reference
git clone https://github.com/bsxfun/pffdtd.git reference/pffdtd

# .gitignoreに追加（Git管理外、参考実装のため）
echo "reference/pffdtd/" >> .gitignore
```

**理由**:
- PFFDTDはUbuntu/Linux専用で、Windowsネイティブでは動作しない
- 参考実装としてのみ使用し、直接統合しない
- SubmoduleにするとWindows環境でも管理対象になってしまうため、手動管理が適切
- `.gitignore`に追加することで、Git管理外として明確化

### 3. Submoduleの初期化（新規クローン時）

```bash
# プロジェクトをクローンした後、Submoduleを初期化
git submodule update --init --recursive
```

### 4. CMakeLists.txtの設定

```cmake
# Eigen (ヘッダーのみ、Submodule)
include_directories(${CMAKE_SOURCE_DIR}/external/eigen)

# libigl (Submodule)
add_subdirectory(external/libigl)

# PortAudio (既存環境を活用、find_package)
find_package(PortAudio REQUIRED)
target_link_libraries(${PROJECT_NAME} PortAudio::PortAudio)

# CUDA
enable_language(CUDA)
find_package(CUDA REQUIRED)

# PFFDTDは参考実装のため、CMakeLists.txtには含めない
# WSL2環境でのみ手動でコードレビュー
```

### 3. 依存パッケージのインストール

**Windows**:
- Visual Studio 2022
- CUDA Toolkit 12.x
- PortAudio (vcpkgまたは手動ビルド)

**WSL2 Ubuntu 24.04**:
```bash
sudo apt-get update
sudo apt-get install -y \
    build-essential \
    cmake \
    libportaudio2-dev \
    nvidia-cuda-toolkit \
    libeigen3-dev \
    python3-numpy \
    python3-scipy
```

## 注意事項

### ライセンス互換性

- **すべてMIT/BSD/Apache 2.0/MPL 2.0で商用利用可能**
- libiglの一部機能はGPLの可能性があるため、使用機能を確認
- プロジェクトのライセンス方針と整合

### Windows/WSL2互換性

- **libigl, Eigen**: クロスプラットフォーム対応 ✅ (Windows/WSL2両方で動作)
- **PFFDTD**: **Ubuntu/Linux専用** ⚠️ (Windowsネイティブでは動作しない、WSL2 Ubuntuで利用可能)
- **PortAudio**: 既にWindows環境あり ✅ (Windows/WSL2両方で動作)

### パフォーマンス影響

- **libigl/Eigen**: ヘッダーベースでオーバーヘッド最小
- **PFFDTD**: 参考実装のみで統合しないため影響なし
- **Thrust/CUB**: CUDA標準で最適化済み

## 次のステップ

1. ✅ ライブラリ調査完了（本ドキュメント）
2. ⏳ リポジトリのクローンと調査
3. ⏳ CMake統合の準備
4. ⏳ 動作確認とサンプルコードの実行
5. ⏳ 本プロジェクトの要件との適合性確認

## 参考リンク

- [PFFDTD GitHub](https://github.com/bsxfun/pffdtd)
- [libigl GitHub](https://github.com/libigl/libigl)
- [Eigen GitLab](https://gitlab.com/libeigen/eigen)
- [PortAudio GitHub](https://github.com/PortAudio/portaudio)
- [CUDA Toolkit](https://developer.nvidia.com/cuda-toolkit)

