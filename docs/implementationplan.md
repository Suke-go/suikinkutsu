# 水琴窟物理計算合成システム - 実装計画

## 実装アーキテクチャ概要

本システムは4つの主要モジュールから構成され、各モジュールが独立して開発・検証可能な設計となっています。

```
┌─────────────────────────────────────────────────────────┐
│  モジュール1: 物理演算エンジン (Hydrodynamic Source)    │
│  - 水滴パラメータ → 気泡生成判定 → 音源波形生成         │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  モジュール2: 前処理・メッシュ生成 (Geometry & Mesh)   │
│  - 瓶形状のSDF生成 → IBM境界ノード分類                  │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  モジュール3: FDTDソルバー (Acoustic Propagation)       │
│  - CUDA実装の27点IWBスキーム → 境界条件処理             │
└─────────────────────────────────────────────────────────┘
                          ↓
┌─────────────────────────────────────────────────────────┐
│  モジュール4: 統合と出力 (Integration)                  │
│  - ソフトソース注入 → リスナー収音 → オーディオ出力     │
└─────────────────────────────────────────────────────────┘
```

## モジュール1: 物理演算エンジン（Hydrodynamic Source）

### 目的
水滴の物理パラメータ（半径、落下高さ）から、FDTDグリッドに注入する音源信号を生成する。

### Task 1.1: 衝突物理パラメータ算出

**入力**:
- `drop_radius_mm` (float): 水滴半径 [mm]
- `fall_height_m` (float): 落下高さ [m]

**処理**:
1. 衝突速度の計算: $U = \sqrt{2 \cdot g \cdot h}$ (g = 9.8 m/s²)
2. ウェーバー数の計算: $We = \frac{\rho U^2 D}{\sigma}$
3. フルード数の計算: $Fr = \frac{U^2}{g D}$
   - 水温による水の密度 $\rho$ と表面張力 $\sigma$ の補正テーブルを参照

**出力**:
- `weber_number` (float)
- `froude_number` (float)

**実装言語**: Python (NumPy)

### Task 1.2: レジーム判定と気泡パラメータ予測

**入力**:
- `weber_number` (float)
- `froude_number` (float)

**処理**:
1. Oguz & Prosperettiのレジームマップ評価:
   - 下限: $We_l = 41.3 Fr^{0.179}$
   - 上限: $We_u = 48.3 Fr^{0.247}$
   - 条件: $We_l < We < We_u$ を判定
2. 範囲外の場合: `is_bubble = False` を返す（スプラッシュノイズのみ）
3. 範囲内の場合:
   - Pumphreyの実験データに基づき、気泡半径 $R_0$ を確率的に決定
   - 正規分布 $N(\mu, \sigma)$ を仮定（$\mu$は実験値から補間）

**出力**:
- `is_bubble` (bool)
- `bubble_radius` (float) [m] (is_bubble=Trueの場合のみ有効)

**実装言語**: Python (NumPy, SciPy)

### Task 1.3: Minnaert波形生成

**入力**:
- `bubble_radius` (float) [m]

**処理**:
1. Minnaert周波数の計算:
   $$f_M = \frac{1}{2\pi R_0} \sqrt{\frac{3\kappa p_0}{\rho}}$$
   - ポリトロピック指数 $\kappa$: 気泡径に応じて 1.0（等温）～1.4（断熱）間で線形補間
   - 静水圧 $p_0$: 大気圧 + 水圧（水位から計算）
2. 総減衰係数の計算:
   $$\delta_{total} = \delta_{rad} + \delta_{vis} + \delta_{th}$$
   - 放射減衰: $\delta_{rad} = k R_0$ (k: 波数)
   - 粘性減衰: $\delta_{vis} = \frac{4\mu}{\rho \omega R_0^2}$
   - 熱的減衰: $\delta_{th}$ (文献9の式を参照)
3. 音源波形の生成:
   $$q(t) = A e^{-\delta_{total} t} \sin(2\pi f_M t)$$
   - 振幅 $A$: 気泡体積変化から推定
   - 時間配列: サンプリングレートに合わせて生成

**出力**:
- `source_signal_array` (numpy.ndarray): 時間系列波形

**実装言語**: Python (NumPy)

## モジュール2: 前処理・メッシュ生成（Geometry & Mesh）

### 目的
水琴窟の瓶形状をFDTDグリッドにマッピングし、境界条件を準備する。

### Task 2.1: 符号付き距離場（SDF）生成

**入力**:
- 瓶の断面プロファイル（スプライン曲線データ）

**処理**:
1. 回転体として3D形状を定義
2. 全グリッド点 $(i,j,k)$ について、壁面までの最短距離 $\phi$ を計算
   - 内部: $\phi < 0$
   - 外部: $\phi > 0$
   - 壁面上: $\phi = 0$

**出力**:
- `sdf_grid` (3D float array): 符号付き距離場

**実装言語**: Python (NumPy) または C++

### Task 2.2: IBM境界ノード分類

**入力**:
- `sdf_grid` (3D float array)

**処理**:
1. $\phi$ の符号が隣接点と異なるセルを「境界セル」としてマーク
2. 境界セルにおける法線ベクトルの計算: $\vec{n} = \nabla \phi$
   - 勾配は中心差分で計算

**出力**:
- `boundary_mask` (3D bool array): 境界セルのマスク
- `normal_vectors` (3D float array): 法線ベクトル場

**実装言語**: Python (NumPy) または C++

## モジュール3: FDTDソルバー（Acoustic Propagation）

### 目的
CUDAによる波動方程式の高速解法を実装する。

### Task 3.1: 境界フィルタ係数算出（Python/Scipy）

**入力**:
- 多孔質セラミックスのBiotパラメータ:
  - 空隙率 (Porosity, $\phi$)
  - 流れ抵抗 (Flow Resistivity, $\sigma$)
  - 屈曲度 (Tortuosity, $\alpha_{\infty}$)
  - 特性長 (Characteristic Lengths, $\Lambda, \Lambda'$)

**処理**:
1. 周波数ベクトル $\omega$ に対する理論反射係数 $R_{theory}(\omega)$ を計算
   - Biot理論から実効密度 $\rho_{eff}(\omega)$ と実効体積弾性率 $K_{eff}(\omega)$ を算出
   - 特性インピーダンス $Z_w(\omega)$ を導出
   - 反射係数: $R(\omega) = \frac{Z_w(\omega) - \rho_0 c_0}{Z_w(\omega) + \rho_0 c_0}$
2. IIRフィルタ係数の最適化:
   - `scipy.optimize.minimize` を使用
   - 目的関数: $|R_{theory}(\omega) - R_{filter}(\omega)|^2$ の最小化
   - 制約条件: フィルタの安定性（極が単位円内）
3. 不安定な場合はペナルティを与えて再最適化

**出力**:
- `filter_coeffs_a` (array): IIRフィルタの分母係数
- `filter_coeffs_b` (array): IIRフィルタの分子係数

**実装言語**: Python (NumPy, SciPy)

### Task 3.2: CUDAカーネル実装（27点ステンシル）

**入力**:
- `p_old` (3D float array): 前のタイムステップの圧力場
- `p_current` (3D float array): 現在のタイムステップの圧力場
- `coefficients` (struct): Kowalczyk係数 $a, b, c$

**処理**:
1. `__global__` 関数 `update_pressure_iwb` を定義
2. 27点ステンシルの計算:
   $$u_l^{n+1} = 2u_l^n - u_l^{n-1} + \lambda^2 \left[ a \sum_{axial} (u - u_l^n) + b \sum_{planar} (u - u_l^n) + c \sum_{cubic} (u - u_l^n) \right]$$
3. メモリアクセス最適化:
   - `__shfl_down_sync` を用いたレジスタシフト
   - 2.5Dブロッキングによる共有メモリ活用
   - グローバルメモリアクセスの最小化

**最適化目標**:
- 占有率（Occupancy）> 50%
- L2キャッシュヒット率 > 80%

**実装言語**: CUDA C++

### Task 3.3: 境界条件カーネル（DIF + IBM）

**処理**:
1. 境界マスクされたノードに対してのみ実行
2. DIF（デジタル・インピーダンス・フィルタ）の適用:
   - 過去の圧力履歴を用いて畳み込み演算
   - 壁面インピーダンスを反映した反射波を加算
3. IBM補間:
   - サブグリッド解像度の壁位置を反映
   - 境界までの距離に応じた重み付け補間

**実装言語**: CUDA C++

## モジュール4: 統合と出力（Integration）

### Task 4.1: ソフトソース注入

**入力**:
- `source_signal` (array): モジュール1で生成された音源波形
- 衝突位置座標 $(x, y, z)$

**処理**:
1. 座標を含むセル $(i, j, k)$ を特定
2. トライリニア補間係数 $w$ を計算
3. 近傍8点に $w \cdot q(t)$ を加算（Inject）
   - ガウス関数などで空間的に数セル分になまらせる

**実装言語**: CUDA C++

### Task 4.2: リスナー収音とPortAudio出力

**入力**:
- リスナー位置座標
- バイノーラルIR（HRTF）: オプション

**処理**:
1. リスナー位置での圧力を補間して取得（CUDAカーネル）
2. 必要に応じてHRTF畳み込みを行い、ステレオ/バイノーラル出力
3. PortAudioによるリアルタイムオーディオストリーミング

**PortAudio実装詳細**:
- **ストリーム設定**:
  - サンプリングレート: 48000 Hz（水琴窟の周波数特性を考慮）
  - チャンネル数: 2（ステレオ）またはバイノーラル
  - バッファサイズ: 128-256サンプル（低レイテンシー）
  - データ形式: `paFloat32` (32-bit float)
- **コールバック関数**:
  - CUDAから取得した圧力データをオーディオバッファに変換
  - リングバッファによる非同期データ転送
  - オーバーフロー/アンダーフロー処理

**実装言語**: CUDA C++ + C++ (PortAudio)

## 既存ライブラリの調査と選定

### 調査結果サマリー

本プロジェクトの要件に適合する既存ライブラリを調査し、以下の選定を行いました。特に、Ubuntu/Linux環境で開発されているライブラリが多いため、WSL2環境での互換性も考慮しています。

### 選定ライブラリ一覧

#### 1. FDTD/CUDA関連ライブラリ

##### ✅ **PFFDTD** (推奨・参考実装)

**リポジトリ**: https://github.com/bsxfun/pffdtd  
**ライセンス**: MIT  
**環境**: **Ubuntu/Linux専用** (Windowsネイティブでは動作しない)

**特徴**:
- 3D空間での音響FDTDシミュレーション
- NVIDIA GPU (CUDA) 最適化済み
- 大規模シミュレーション対応（最大30億ノード、250GBメモリ）
- オープンソースで実装が参考になる
- **Ubuntu/Linux環境で開発・動作確認済み**

**本プロジェクトでの活用方針**:
- **参考実装として活用**: 27点IWBスキームの実装パターンを参考
- **メモリアクセス最適化の参考**: 2.5Dブロッキングなどの最適化手法を学習
- **直接統合はしない**: 本プロジェクトの要件（27点IWB、Biot理論、IBM）に特化した実装が必要
- **環境要件**: WSL2 Ubuntu 24.04環境でコードレビュー・学習を実施

**選定理由**:
- CUDA最適化されたFDTD実装のベストプラクティスを学習できる
- MITライセンスで商用利用可能
- 大規模シミュレーションの実績あり

**注意事項**:
- **Ubuntu/Linux専用**: Windowsネイティブ環境では動作しない
- **WSL2環境での利用推奨**: 参考実装としてコードレビューを行う場合はWSL2 Ubuntuが必要
- 標準的な7点ステンシルベース（27点IWBではない）
- 本プロジェクトの特殊要件（気泡生成、多孔質境界）には対応していない
- 参考実装として活用し、独自実装を推奨

##### ⚠️ **Dispersive FDTD** (参考)

**リポジトリ**: ArXiv論文ベース  
**環境**: 研究コード（実装詳細要確認）

**特徴**:
- 線形分散媒質のFDTD実装
- Lorentz分散媒質のモデリング

**本プロジェクトでの活用**:
- 分散媒質の扱い方の参考（ただし、水琴窟は非分散媒質）
- 直接的な活用は限定的

#### 2. 符号付き距離場（SDF）生成ライブラリ

##### ✅ **libigl** (推奨)

**リポジトリ**: https://github.com/libigl/libigl  
**ライセンス**: MPL 2.0 (一部GPL)  
**環境**: クロスプラットフォーム (Windows/Linux/macOS)

**特徴**:
- 幾何学処理ライブラリ（SDF機能含む）
- Eigenベースの軽量設計
- CMake統合が容易
- 豊富なドキュメントとサンプル

**本プロジェクトでの活用**:
- 回転体からのSDF生成
- 法線ベクトル計算
- 境界セルの分類

**選定理由**:
- 軽量で統合しやすい
- アクティブなメンテナンス
- クロスプラットフォーム対応

##### ✅ **Eigen** (必須)

**リポジトリ**: https://gitlab.com/libeigen/eigen  
**ライセンス**: MPL 2.0  
**環境**: ヘッダーのみ（クロスプラットフォーム）

**特徴**:
- ヘッダーのみの線形代数ライブラリ
- 高速な行列演算
- libiglの依存関係としても必要

**本プロジェクトでの活用**:
- 幾何学計算（ベクトル、行列演算）
- SDF計算の基盤
- フィルタ係数最適化の数値計算

**選定理由**:
- ヘッダーのみで軽量
- 広く使われており信頼性が高い
- 本プロジェクトの要件に十分

#### 3. 数値計算・最適化ライブラリ

##### ✅ **SciPy** (既に使用予定)

**用途**: Python側の数値計算、IIRフィルタ係数最適化

**機能**:
- `scipy.optimize.minimize`: 非線形最適化
- `scipy.signal.invfreqz`: IIRフィルタ設計
- `scipy.signal.freqz`: 周波数応答解析

**選定理由**: 標準的なPython科学計算ライブラリ、十分な機能

##### ⚠️ **ceres-solver** (オプション)

**リポジトリ**: http://ceres-solver.org/  
**ライセンス**: BSD  
**環境**: クロスプラットフォーム

**用途**: C++側での非線形最適化（必要に応じて）

**選定方針**: 現時点ではSciPyで十分。C++側で最適化が必要になった場合に検討。

#### 4. 多孔質媒体・Biot理論関連

##### ❌ **既存ライブラリなし** (自前実装が必要)

**調査結果**:
- Biot理論の実装例は学術論文ベースが多く、オープンソースライブラリは見つからず
- 建築音響シミュレーションの商用ソフトウェア（Odeon, CATT-Acoustic等）は存在するが、オープンソースではない

**対応方針**:
- 実装計画のTask 3.1に従い、SciPyを用いて自前実装
- Biot理論の数式を直接実装（文献3を参照）

#### 5. CUDAユーティリティライブラリ

##### ✅ **Thrust** (CUDA Toolkit標準)

**提供元**: NVIDIA (CUDA Toolkitに含まれる)  
**ライセンス**: Apache 2.0

**用途**: 
- 並列アルゴリズム（reduce, scan等）
- 必要に応じて使用

**選定理由**: CUDA Toolkit標準、追加依存関係なし

##### ✅ **CUB** (CUDA Toolkit標準)

**提供元**: NVIDIA (CUDA Toolkitに含まれる)  
**ライセンス**: BSD

**用途**:
- ブロックレベルのプリミティブ
- 共有メモリ管理の最適化

**選定理由**: CUDA Toolkit標準、高性能なプリミティブ

#### 6. オーディオ処理ライブラリ

##### ✅ **PortAudio** (既に選定済み)

**リポジトリ**: https://github.com/PortAudio/portaudio  
**ライセンス**: MIT  
**環境**: クロスプラットフォーム

**選定理由**:
- 既存環境あり
- クロスプラットフォーム対応
- 十分な機能とドキュメント

### ライブラリ統合計画

#### Phase 0: ライブラリ調査とセットアップ（開発開始前）

1. **統合ライブラリのセットアップ（Submodule）**:
   - libiglとEigenをGit submoduleとして追加
   - **環境**: Windows/WSL2両環境で動作可能（クロスプラットフォーム）
   - CMakeでプロジェクトに統合
   - SDF生成機能の動作確認
   - 回転体からのSDF生成のテスト

2. **PFFDTDの調査** (WSL2 Ubuntu環境で実施):
   - WSL2 Ubuntu 24.04環境で`reference/pffdtd/`に手動クローン
   - `.gitignore`に`reference/pffdtd/`を追加（Git管理外）
   - コードレビューとCUDA最適化パターンの学習
   - 27点IWBスキームへの拡張可能性の評価
   - **注意**: PFFDTDはUbuntu/Linux専用のため、Windowsネイティブでは動作しない
   - **管理方針**: Submoduleにしない（WSL2環境でのみ使用、Git管理外）

3. **PortAudioの設定**:
   - 既存環境を活用（find_packageで検出）
   - Windows/WSL2両環境での動作確認
   - CMakeLists.txtでPortAudioを検出・リンク

4. **依存関係の整理**:
   - CMakeLists.txtの作成
   - 各ライブラリのバージョン固定
   - Windows/WSL2両環境でのビルド確認

#### 統合アーキテクチャ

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

### ライブラリ選定のまとめ

| カテゴリ | ライブラリ | 用途 | 統合方法 | 管理方法 | 環境要件 |
|---------|-----------|------|---------|---------|---------|
| FDTD参考 | PFFDTD | 参考実装 | コードレビュー・学習用 | 手動管理（.gitignore） | WSL2 Ubuntu専用 |
| 幾何学処理 | libigl | SDF生成 | CMake統合 | **Git submodule** | Windows/WSL2両対応 |
| 線形代数 | Eigen | 数値計算基盤 | CMake統合（libigl依存） | **Git submodule** | Windows/WSL2両対応 |
| 数値計算 | SciPy | Python最適化 | pip install | pip管理 | Windows/WSL2両対応 |
| CUDA | Thrust/CUB | CUDAユーティリティ | CUDA Toolkit標準 | システム標準 | Windows/WSL2両対応 |
| オーディオ | PortAudio | オーディオI/O | find_package | 既存環境活用 | Windows/WSL2両対応 |

### 注意事項

1. **PFFDTDの活用方針**:
   - 直接統合はしない（要件が異なる）
   - 参考実装としてコードを学習
   - 27点IWBスキームは独自実装

2. **ライセンス互換性**:
   - すべてMIT/BSD/Apache 2.0/MPL 2.0で商用利用可能
   - libiglの一部機能はGPLの可能性があるため、使用機能を確認

3. **Windows/WSL2互換性**:
   - libigl, Eigen: クロスプラットフォーム対応
   - PFFDTD: Linux向けだが、WSL2で動作可能
   - PortAudio: 既にWindows環境あり

4. **パフォーマンス影響**:
   - libigl/Eigen: ヘッダーベースでオーバーヘッド最小
   - PFFDTD: 参考実装のみで統合しないため影響なし

### 次のステップ

1. **統合ライブラリのSubmodule追加** (Windows/WSL2両環境で実施):
   ```bash
   # 実際にプロジェクトに統合するライブラリ（クロスプラットフォーム）
   git submodule add https://github.com/libigl/libigl.git external/libigl
   git submodule add https://gitlab.com/libeigen/eigen.git external/eigen
   ```

2. **PFFDTDの手動クローン** (WSL2 Ubuntu環境でのみ実施):
   ```bash
   # WSL2 Ubuntu環境で実行
   mkdir -p reference
   git clone https://github.com/bsxfun/pffdtd.git reference/pffdtd
   
   # .gitignoreに追加（Git管理外）
   echo "reference/pffdtd/" >> .gitignore
   ```

3. **Submoduleの初期化** (新規クローン時):
   ```bash
   git submodule update --init --recursive
   ```

2. **CMake統合の準備**:
   - CMakeLists.txtの作成
   - 各ライブラリの検出とリンク設定

3. **動作確認**:
   - 各ライブラリのサンプルコードの実行
   - 本プロジェクトの要件との適合性確認

## 実装順序と依存関係

### Phase 0: プロジェクトセットアップとライブラリ統合（1週間）

#### 0.1 プロジェクト構造の構築

**タスク**:
1. ディレクトリ構造の作成
2. `.gitignore`の設定
3. 初期CMakeLists.txtの作成

**ディレクトリ構造**:
```
suikinkutsu/
├── external/          # Submodule（統合ライブラリ）
│   ├── libigl/       # Git submodule
│   └── eigen/        # Git submodule
├── reference/        # 参考実装（Git管理外）
│   └── pffdtd/       # .gitignore対象
├── src/
│   ├── physics/      # モジュール1
│   ├── geometry/      # モジュール2
│   ├── fdtd/         # モジュール3
│   └── audio/        # モジュール4
├── tests/            # 単体テスト
├── docs/             # ドキュメント
├── CMakeLists.txt
└── README.md
```

#### 0.2 統合ライブラリのセットアップ（Submodule）

**環境**: Windows/WSL2両環境で実施

**手順**:
```bash
# 1. libiglとEigenをSubmoduleとして追加
git submodule add https://github.com/libigl/libigl.git external/libigl
git submodule add https://gitlab.com/libeigen/eigen.git external/eigen

# 2. Submoduleの初期化（新規クローン時）
git submodule update --init --recursive
```

**検証**:
- [ ] Submoduleが正しく追加されている
- [ ] CMakeでlibiglとEigenが検出できる
- [ ] サンプルコードがビルドできる

#### 0.3 PFFDTDの調査（WSL2 Ubuntu環境でのみ）

**環境**: WSL2 Ubuntu 24.04

**手順**:
```bash
# WSL2環境で実行
mkdir -p reference
git clone https://github.com/bsxfun/pffdtd.git reference/pffdtd
echo "reference/pffdtd/" >> .gitignore
```

**調査項目**:
- [ ] CUDA最適化パターンの理解
- [ ] メモリアクセスパターンの分析
- [ ] 27点IWBスキームへの拡張可能性の評価
- [ ] 参考にすべき実装パターンの特定

**成果物**:
- PFFDTDコードレビューノート
- 参考実装パターンのリスト

#### 0.4 CMakeプロジェクトの構築

**タスク**:
1. メインCMakeLists.txtの作成
2. 各モジュールのCMakeLists.txtの作成
3. PortAudioの検出設定
4. CUDA設定

**CMakeLists.txt（メイン）**:
```cmake
cmake_minimum_required(VERSION 3.20)
project(suikinkutsu LANGUAGES CXX CUDA)

# C++標準設定
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)

# Eigen (ヘッダーのみ)
include_directories(${CMAKE_SOURCE_DIR}/external/eigen)

# libigl
add_subdirectory(external/libigl)

# PortAudio
find_package(PortAudio REQUIRED)

# CUDA
enable_language(CUDA)
find_package(CUDA REQUIRED)

# ソースディレクトリ
add_subdirectory(src)
```

**検証**:
- [ ] Windows環境でビルド成功
- [ ] WSL2環境でビルド成功
- [ ] すべてのライブラリが正しくリンクされる

#### 0.5 開発環境の最終確認

**Windows環境**:
- [ ] Visual Studio 2022インストール済み
- [ ] CUDA Toolkit 12.xインストール済み
- [ ] PortAudio環境確認済み
- [ ] CMake 3.20以上インストール済み

**WSL2環境**:
- [ ] Ubuntu 24.04セットアップ済み
- [ ] CUDA Toolkit for WSL2インストール済み
- [ ] 必要なパッケージインストール済み
- [ ] PFFDTDクローン済み

**成果物**:
- 動作するCMakeプロジェクト
- 開発環境セットアップガイド

---

### Phase 1: 物理モデルの単体実装と検証（2-3週間）

#### 1.1 Task 1.1: 衝突物理パラメータ算出

**実装**:
- ファイル: `src/physics/drop_physics.py`
- 関数: `calculate_collision_parameters(drop_radius_mm, fall_height_m)`
- 依存: NumPy

**検証**:
- [ ] 衝突速度の計算が正しい（既知の値でテスト）
- [ ] ウェーバー数・フルード数の計算が正しい
- [ ] 水温補正テーブルが正しく動作

**テストケース**:
- 水滴半径: 1.0mm, 2.0mm, 3.0mm
- 落下高さ: 0.1m, 0.5m, 1.0m
- 水温: 10°C, 20°C, 30°C

#### 1.2 Task 1.2: レジーム判定と気泡パラメータ予測

**実装**:
- ファイル: `src/physics/regime_detection.py`
- 関数: `detect_bubble_regime(weber_number, froude_number)`
- 依存: NumPy, SciPy

**検証**:
- [ ] レジームマップの境界が正しい
- [ ] 気泡生成判定がOguz/Prosperettiマップと一致
- [ ] 気泡半径の確率分布が適切

**テストケース**:
- 境界付近のパラメータで多数試行
- 適合率100%を確認

#### 1.3 Task 1.3: Minnaert波形生成

**実装**:
- ファイル: `src/physics/minnaert_source.py`
- 関数: `generate_minnaert_waveform(bubble_radius, water_level)`
- 依存: NumPy

**検証**:
- [ ] Minnaert周波数の精度: 誤差 < 1.0%
- [ ] 減衰率の精度: 誤差 < 5.0%
- [ ] 波形のエンベロープが理論値と一致

**テストケース**:
- 気泡半径: 0.5mm, 1.0mm, 2.0mm
- 水位: 0.1m, 0.3m, 0.5m

#### 1.4 物理モデルの統合テスト

**タスク**:
1. モジュール1の統合
2. エンドツーエンドテスト
3. 物理的妥当性の検証

**検証項目**:
- [ ] Minnaert周波数精度: 誤差 < 1.0%
- [ ] 気泡減衰率: 誤差 < 5.0%
- [ ] レジームマップ整合性: 適合率 100%

**成果物**:
- 動作する物理モデルモジュール
- 検証レポート

---

### Phase 2: 幾何学処理の実装（1-2週間）

#### 2.1 Task 2.1: SDF生成（libigl使用）

**実装**:
- ファイル: `src/geometry/sdf_generation.cpp`
- 関数: `generate_sdf(profile_points, grid_size)`
- 依存: libigl, Eigen

**手順**:
1. 瓶の断面プロファイルを定義（スプライン曲線）
2. libiglを使用して回転体を生成
3. 3Dグリッド上でSDFを計算

**検証**:
- [ ] SDF値が正しい（既知の形状でテスト）
- [ ] 法線ベクトルが正しい
- [ ] パフォーマンスが許容範囲内

#### 2.2 Task 2.2: IBM境界ノード分類

**実装**:
- ファイル: `src/geometry/ibm_boundary.cpp`
- 関数: `classify_boundary_nodes(sdf_grid)`
- 依存: Eigen

**検証**:
- [ ] 境界セルのマスクが正しい
- [ ] 法線ベクトルが正しい
- [ ] IBM形状精度: 階段状ノイズなし

**テストケース**:
- 球面境界での検証
- 解析解（Mie散乱の音響版）との比較

#### 2.3 幾何学処理の統合テスト

**検証項目**:
- [ ] IBM形状精度: 階段状ノイズなし
- [ ] SDF生成のパフォーマンス
- [ ] 境界ノード分類の正確性

**成果物**:
- 動作する幾何学処理モジュール
- 検証レポート

---

### Phase 3: FDTDソルバーの実装（4-6週間）

#### 3.1 Task 3.1: 境界フィルタ係数算出（Python）

**実装**:
- ファイル: `src/fdtd/biot_filter_design.py`
- 関数: `design_impedance_filter(biot_params)`
- 依存: NumPy, SciPy

**手順**:
1. Biot理論から理論反射係数を計算
2. IIRフィルタ係数を最適化
3. フィルタの安定性を確認

**検証**:
- [ ] 壁面反射係数: MSE < -30dB
- [ ] フィルタ安定性: 発散なし
- [ ] 周波数特性が理論値と一致

#### 3.2 Task 3.2: 27点IWBスキームのCUDA実装

**実装**:
- ファイル: `src/fdtd/cuda_iwb_solver.cu`
- カーネル: `update_pressure_iwb`
- 依存: CUDA Toolkit

**手順**:
1. PFFDTDのコードレビューから最適化パターンを学習
2. 27点ステンシルの実装
3. メモリアクセス最適化（2.5Dブロッキング、レジスタシャッフル）
4. パフォーマンス最適化

**検証**:
- [ ] 分散誤差（等方性）: 誤差 < 0.2%
- [ ] スループット: > 1000 MCells/sec
- [ ] メモリ帯域効率: > 80%
- [ ] 占有率: > 50%

**最適化目標**:
- L2キャッシュヒット率 > 80%
- グローバルメモリアクセスの最小化

#### 3.3 Task 3.3: 境界条件カーネル（DIF + IBM）

**実装**:
- ファイル: `src/fdtd/cuda_boundary_conditions.cu`
- カーネル: `apply_boundary_conditions`
- 依存: CUDA Toolkit

**検証**:
- [ ] DIFが正しく動作
- [ ] IBM補間が正しい
- [ ] 境界条件が安定

#### 3.4 FDTDソルバーの統合テスト

**検証項目**:
- [ ] 分散誤差、等方性の検証
- [ ] パフォーマンス検証
- [ ] スケーラビリティの確認

**成果物**:
- 動作するFDTDソルバー
- パフォーマンスレポート

---

### Phase 4: 統合と最適化（2-3週間）

#### 4.1 Task 4.1: ソフトソース注入

**実装**:
- ファイル: `src/fdtd/cuda_source_injection.cu`
- カーネル: `inject_soft_source`
- 依存: CUDA Toolkit

**検証**:
- [ ] ソース注入が正しく動作
- [ ] エイリアシングがない
- [ ] パフォーマンスが許容範囲内

#### 4.2 Task 4.2: PortAudio統合とリスナー収音

**実装**:
- ファイル: `src/audio/portaudio_stream.cpp`
- クラス: `AudioStream`
- 依存: PortAudio

**手順**:
1. PortAudioストリームの初期化
2. コールバック関数の実装
3. CUDAからのデータ転送
4. リアルタイムストリーミング

**検証**:
- [ ] オーディオストリームが正しく動作
- [ ] レイテンシーが許容範囲内
- [ ] オーバーフロー/アンダーフローがない

#### 4.3 エンドツーエンド統合テスト

**タスク**:
1. 全モジュールの統合
2. エンドツーエンドテスト
3. パフォーマンス最適化
4. 聴感評価

**検証項目**:
- [ ] 音の分離明瞭性
- [ ] 水位変調効果の感知可能性
- [ ] 材質感（陶器らしさ）
- [ ] パフォーマンス目標の達成

**成果物**:
- 完成したシステム
- 統合テストレポート
- 聴感評価レポート

## 検証指標（PM-VL）

各フェーズで以下の検証を実施：

### フェーズ1: 物理モデルの単体検証
- Minnaert周波数精度: 誤差 < 1.0%
- 気泡減衰率: 誤差 < 5.0%
- レジームマップ整合性: 適合率 100%
- 分散誤差（等方性）: 誤差 < 0.2%

### フェーズ2: 境界・材質モデルの検証
- 壁面反射係数: MSE < -30dB
- フィルタ安定性: 発散なし
- IBM形状精度: 階段状ノイズなし

### フェーズ3: パフォーマンス検証
- スループット: > 1000 MCells/sec
- メモリ帯域効率: > 80%
- スケーラビリティ: 線形向上 (> 90%)

### フェーズ4: 聴感・感性評価
- 音の分離明瞭性
- 水位変調効果の感知可能性
- 材質感（陶器らしさ）

## 開発環境の選択

### 環境オプション

本プロジェクトは以下の2つの環境で実装可能です：

#### オプション1: Windows ネイティブ + PortAudio

**構成**:
- OS: Windows 10/11
- GPU: NVIDIA GeForce RTX 4060 (WDDMドライバー)
- オーディオI/O: PortAudio (Windows WASAPI/ASIO)
- CUDA: CUDA Toolkit for Windows
- 開発環境: Visual Studio 2019/2022 + NVCC

**メリット**:
- ネイティブパフォーマンス（WDDMオーバーヘッドなし）
- Visual Studioの統合開発環境が利用可能
- Windows専用の最適化が可能
- デバッグツール（Nsight, Visual Studio Debugger）が充実
- PortAudioのWASAPI/ASIOバックエンドで低レイテンシー

**デメリット**:
- Windows固有のビルド設定が必要
- クロスプラットフォーム互換性が低い

**推奨設定**:
- CUDA Toolkit 12.x
- PortAudio v19.7.0以降
- Visual Studio 2022 (MSVC v143)
- CMake 3.20以上

#### オプション2: WSL2 Ubuntu 24.04 + PortAudio

**構成**:
- OS: WSL2 (Ubuntu 24.04)
- GPU: NVIDIA GeForce RTX 4060 (WSL2 CUDAサポート)
- オーディオI/O: PortAudio (ALSA/PulseAudio)
- CUDA: CUDA Toolkit for Linux (WSL2)
- 開発環境: GCC/G++, NVCC

**メリット**:
- Linux標準ツールチェーンが使用可能
- クロスプラットフォーム互換性が高い
- サーバー環境への移植が容易
- パッケージ管理（apt）が便利
- 将来のLinux本番環境への移行が容易

**デメリット**:
- WSL2でのCUDAパフォーマンスが若干低下する可能性（通常5-10%）
- Windowsホストとのオーディオデバイス共有に制約がある場合あり
- X11転送が必要な場合がある

**推奨設定**:
- WSL2 CUDA Driver (Windows側でNVIDIA Driver 525.60.13以上)
- CUDA Toolkit 12.x for Linux
- PortAudio v19.7.0以降
- GCC 13 (Ubuntu 24.04デフォルト)
- CMake 3.20以上

### 推奨環境選択

**RTX 4060 + WDDM環境での推奨**: **Windows ネイティブ**

**理由**:
1. **パフォーマンス**: WDDM環境ではネイティブWindows実装が最適
2. **デバッグ**: Visual Studio + Nsightの統合デバッグ環境が強力
3. **オーディオレイテンシー**: WASAPI/ASIOによる低レイテンシー実現が容易
4. **開発効率**: Windows環境での開発ツールが充実

**WSL2を選択する場合の条件**:
- 将来的にLinux本番環境への移行を検討している
- クロスプラットフォーム互換性を重視
- サーバーサイドでの実行も想定している
- **PFFDTDなどのUbuntu専用ライブラリを参考実装として活用したい場合**

### PortAudio統合

**Task 4.2の拡張: PortAudio実装**

**実装言語**: C++ (PortAudio C API)

**処理**:
1. PortAudioの初期化:
   ```cpp
   Pa_Initialize();
   PaStreamParameters outputParameters;
   // デバイス選択とパラメータ設定
   ```
2. ストリームコールバックの実装:
   - CUDAから取得した圧力データをオーディオバッファに変換
   - サンプリングレート: 48kHz推奨（水琴窟の周波数特性を考慮）
   - バッファサイズ: 低レイテンシーのため128-256サンプル
3. リアルタイムストリーミング:
   - FDTD計算とオーディオ出力の非同期処理
   - リングバッファによるデータ転送

**Windows (WASAPI)特有の設定**:
- `PaWasapi_Initialize()` でWASAPIバックエンドを明示的に選択
- 排他モード（Exclusive Mode）でレイテンシー最小化
- または共有モード（Shared Mode）で互換性重視

**WSL2 (ALSA/PulseAudio)特有の設定**:
- PulseAudio経由でWindowsホストのオーディオデバイスにアクセス
- またはALSA直接アクセス（root権限が必要な場合あり）

## 技術スタック

### 共通
- **言語**: Python 3.x, CUDA C++, C++ (PortAudio統合用)
- **ライブラリ**: 
  - **数値計算**: NumPy, SciPy
  - **幾何学処理**: libigl (SDF生成), Eigen (線形代数)
  - **オーディオI/O**: PortAudio v19.7.0以降
  - **CUDAユーティリティ**: Thrust, CUB (CUDA Toolkit標準)
  - **参考実装**: PFFDTD (学習・参考用、直接統合しない)
  - **オプション**: PyCUDA (Python-CUDAブリッジ)
- **GPU**: NVIDIA GeForce RTX 4060 (Compute Capability 8.9)
- **CUDA**: CUDA Toolkit 12.x

### Windows ネイティブ
- **開発環境**: Visual Studio 2022 (MSVC v143), NVCC
- **ビルドシステム**: CMake 3.20以上
- **オーディオバックエンド**: PortAudio WASAPI/ASIO

### WSL2 Ubuntu 24.04
- **開発環境**: GCC 13, NVCC
- **ビルドシステム**: CMake 3.20以上
- **オーディオバックエンド**: PortAudio ALSA/PulseAudio
- **追加パッケージ**: 
  - `libportaudio2-dev`
  - `nvidia-cuda-toolkit`
  - `build-essential`
  - `libeigen3-dev` (Eigen、またはGit submodule)
  - `python3-numpy python3-scipy` (Python数値計算)

## 推定開発期間とマイルストーン

| Phase | 期間 | 主要成果物 | 依存関係 |
|-------|------|-----------|---------|
| Phase 0 | 1週間 | プロジェクト構造、ライブラリ統合 | - |
| Phase 1 | 2-3週間 | 物理モデルモジュール、検証レポート | Phase 0完了 |
| Phase 2 | 1-2週間 | 幾何学処理モジュール、SDF生成 | Phase 0完了 |
| Phase 3 | 4-6週間 | FDTDソルバー、パフォーマンスレポート | Phase 1, 2完了 |
| Phase 4 | 2-3週間 | 完成システム、統合テストレポート | Phase 3完了 |

**合計**: 約11-15週間（2.75-3.75ヶ月）

**マイルストーン**:
- **M1 (Week 1)**: プロジェクトセットアップ完了
- **M2 (Week 3-4)**: 物理モデル実装完了
- **M3 (Week 5-6)**: 幾何学処理実装完了
- **M4 (Week 10-12)**: FDTDソルバー実装完了
- **M5 (Week 13-15)**: システム完成

**注意**: 
- Phase 0で既存ライブラリを活用することで、Phase 2-3の開発期間を短縮できる可能性があります
- Phase 1とPhase 2は並行開発可能（依存関係なし）
- Phase 3はPhase 1, 2の完了を待つ必要がある

## リスク管理

### 技術的リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 27点IWBスキームの実装が困難 | 高 | 中 | PFFDTDのコードレビューを徹底、段階的実装 |
| CUDA最適化が目標性能に達しない | 高 | 中 | 早期にプロトタイプを作成、Nsightでプロファイリング |
| Biot理論の実装が複雑 | 中 | 中 | 文献を参照、段階的実装と検証 |
| PortAudioのレイテンシー問題 | 中 | 低 | バッファサイズの調整、WASAPI/ASIOの活用 |

### スケジュールリスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| Phase 3の開発期間が延びる | 高 | 中 | 早期にプロトタイプ作成、段階的検証 |
| ライブラリ統合に時間がかかる | 中 | 低 | Phase 0で十分な時間を確保 |

### 品質リスク

| リスク | 影響度 | 発生確率 | 対策 |
|--------|--------|---------|------|
| 物理的妥当性が確保できない | 高 | 低 | 各フェーズで厳格な検証を実施 |
| パフォーマンス目標に達しない | 中 | 中 | 早期にベンチマーク、最適化の余地を確保 |

## 品質保証プロセス

### 各フェーズでの検証

1. **コードレビュー**: 各タスク完了時に実施
2. **単体テスト**: 各モジュールで実施
3. **統合テスト**: 各フェーズ完了時に実施
4. **パフォーマンステスト**: Phase 3, 4で実施
5. **物理的妥当性検証**: Phase 1, 3で実施

### 検証チェックリスト

各フェーズ完了時に以下を確認：
- [ ] コードレビュー完了
- [ ] 単体テスト通過
- [ ] 統合テスト通過
- [ ] ドキュメント更新
- [ ] 検証レポート作成

