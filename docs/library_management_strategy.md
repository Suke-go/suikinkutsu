# ライブラリ管理戦略

## 管理方針の整理

本プロジェクトでは、ライブラリの用途と環境要件に応じて、適切な管理方法を選択しています。

## ライブラリ分類と管理方法

### 1. 統合ライブラリ（プロジェクトに直接統合）

**管理方法**: **Git Submodule**

| ライブラリ | 環境要件 | 管理方法 | 理由 |
|-----------|---------|---------|------|
| libigl | クロスプラットフォーム | Git submodule | プロジェクトに統合、両環境で使用 |
| Eigen | クロスプラットフォーム | Git submodule | libigl依存、両環境で使用 |

**メリット**:
- バージョン管理が明確
- プロジェクトと一緒にクローン可能
- Windows/WSL2両環境で動作

**セットアップ**:
```bash
git submodule add https://github.com/libigl/libigl.git external/libigl
git submodule add https://gitlab.com/libeigen/eigen.git external/eigen
```

### 2. 参考実装（コードレビュー・学習用）

**管理方法**: **手動管理 + .gitignore**

| ライブラリ | 環境要件 | 管理方法 | 理由 |
|-----------|---------|---------|------|
| PFFDTD | Ubuntu/Linux専用 | 手動クローン + .gitignore | WSL2環境でのみ使用、直接統合しない |

**メリット**:
- Windows環境では不要（Git管理外）
- WSL2環境でのみ必要に応じてクローン
- 参考実装としての位置づけが明確

**セットアップ** (WSL2 Ubuntu環境でのみ):
```bash
mkdir -p reference
git clone https://github.com/bsxfun/pffdtd.git reference/pffdtd
echo "reference/pffdtd/" >> .gitignore
```

### 3. システムライブラリ（既存環境を活用）

**管理方法**: **find_package（CMake）**

| ライブラリ | 環境要件 | 管理方法 | 理由 |
|-----------|---------|---------|------|
| PortAudio | クロスプラットフォーム | find_package | 既存環境あり、システムパッケージ管理を活用 |

**メリット**:
- 既存環境を活用
- システムパッケージ管理と整合
- バージョン管理がシステムに依存

**CMake設定**:
```cmake
find_package(PortAudio REQUIRED)
target_link_libraries(${PROJECT_NAME} PortAudio::PortAudio)
```

### 4. 標準ライブラリ（追加管理不要）

| ライブラリ | 環境要件 | 管理方法 | 理由 |
|-----------|---------|---------|------|
| Thrust/CUB | CUDA Toolkit標準 | 追加管理不要 | CUDA Toolkitに含まれる |
| SciPy | Python標準 | pip install | Pythonパッケージ管理 |

## 整合性チェック

### ✅ 整合性が取れている点

1. **統合ライブラリ（libigl, Eigen）**:
   - クロスプラットフォーム対応
   - Submoduleで管理 → Windows/WSL2両環境で利用可能
   - プロジェクトに直接統合 → バージョン管理が明確

2. **参考実装（PFFDTD）**:
   - Ubuntu/Linux専用
   - 手動管理 + .gitignore → Windows環境では不要
   - WSL2環境でのみ使用 → 環境要件と一致

3. **システムライブラリ（PortAudio）**:
   - クロスプラットフォーム対応
   - find_package → 既存環境を活用
   - システムパッケージ管理と整合

### 📋 管理方針の一貫性

- **実際に統合するライブラリ**: Submodule管理
- **参考実装**: 手動管理（.gitignore）
- **システムライブラリ**: find_package
- **標準ライブラリ**: 追加管理不要

## ディレクトリ構造

```
プロジェクトルート
├── external/          # Submodule（統合ライブラリ）
│   ├── libigl/       # Git submodule
│   └── eigen/        # Git submodule
├── reference/        # 参考実装（Git管理外）
│   └── pffdtd/       # .gitignore対象
├── src/              # ソースコード
└── CMakeLists.txt    # CMake設定
```

## 環境別のセットアップ手順

### Windows ネイティブ環境

```bash
# 1. Submoduleの初期化
git submodule update --init --recursive

# 2. PortAudioは既存環境を活用（find_packageで検出）
# 3. PFFDTDは不要（参考実装のみ、WSL2環境で使用）
```

### WSL2 Ubuntu 24.04環境

```bash
# 1. Submoduleの初期化
git submodule update --init --recursive

# 2. システムパッケージのインストール
sudo apt-get install -y libportaudio2-dev

# 3. PFFDTDのクローン（参考実装として）
mkdir -p reference
git clone https://github.com/bsxfun/pffdtd.git reference/pffdtd
echo "reference/pffdtd/" >> .gitignore
```

## 推奨事項

### ✅ 推奨される方針

1. **統合ライブラリはSubmodule**: libigl, EigenはSubmoduleで管理
2. **参考実装は手動管理**: PFFDTDはWSL2環境でのみ手動クローン
3. **システムライブラリはfind_package**: PortAudioは既存環境を活用

### ⚠️ 注意事項

1. **PFFDTDをSubmoduleにしない理由**:
   - Windows環境では不要（Ubuntu/Linux専用）
   - 参考実装としてのみ使用（直接統合しない）
   - Submoduleにすると、Windows環境でも管理対象になってしまう

2. **環境の選択**:
   - Windowsネイティブ: libigl, Eigen, PortAudioのみで開発可能
   - WSL2 Ubuntu: 全ライブラリ（PFFDTD含む）で開発可能

3. **新規クローン時の手順**:
   ```bash
   # Submoduleの初期化
   git submodule update --init --recursive
   
   # PFFDTDは必要に応じてWSL2環境で手動クローン
   ```

## まとめ

- **整合性**: ✅ 各ライブラリの用途と環境要件に応じた適切な管理方法を選択
- **一貫性**: ✅ 統合ライブラリはSubmodule、参考実装は手動管理、システムライブラリはfind_package
- **実用性**: ✅ Windows/WSL2両環境での開発を考慮した設計

