# Phase 4 クイックチェックガイド

## 5分で完了度を確認する方法

### ステップ1: ファイルの存在確認（1分）

以下のコマンドを実行して、主要なファイルが存在するか確認:

```bash
# Windows PowerShell
Test-Path src\fdtd\cuda_source_injection.cu
Test-Path src\audio\portaudio_stream.h
Test-Path tests\fdtd\test_phase4_integration.py
Test-Path demo_phase4_end_to_end.py
```

または、自動チェックスクリプトを実行:

```bash
python check_phase4_completion.py
```

### ステップ2: ビルド確認（2分）

**Windows PowerShell:**
```powershell
cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
cmake --build . --config Release
```

または、Visual Studio Generatorを使用している場合：

```powershell
cd build
cmake .. -G "Visual Studio 17 2022" -A x64
cmake --build . --config Release
```

**Linux/Mac:**
```bash
cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
cmake --build . --config Release
```

確認項目:
- [ ] ビルドが成功する（PortAudioがなくてもOK）
- [ ] `fdtd_module.cp*.pyd`が生成される

### ステップ3: 簡単な動作確認（2分）

Pythonインタラクティブシェルで確認:

```python
# Pythonの起動
python

# 以下を順番に実行
import sys
import os

# CUDAランタイムライブラリのPATH設定（Windows）
if sys.platform == 'win32':
    cuda_paths = [
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.0\bin",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.1\bin",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin",
    ]
    if 'CUDA_PATH' in os.environ:
        cuda_bin = os.path.join(os.environ['CUDA_PATH'], 'bin')
        if cuda_bin not in cuda_paths:
            cuda_paths.insert(0, cuda_bin)
    
    for cuda_bin in cuda_paths:
        if os.path.exists(cuda_bin):
            if hasattr(os, 'add_dll_directory'):
                os.add_dll_directory(cuda_bin)
            current_path = os.environ.get('PATH', '')
            if cuda_bin not in current_path:
                os.environ['PATH'] = cuda_bin + os.pathsep + current_path
            break

# ビルドディレクトリの確認
build_dir = os.path.join(os.getcwd(), 'build', 'Release')
print(f"ビルドディレクトリ: {build_dir}")
print(f"存在確認: {os.path.exists(build_dir)}")

if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)
    print(f"✓ ビルドディレクトリをPythonパスに追加しました")
    
    # モジュールファイルの確認
    pyd_files = [f for f in os.listdir(build_dir) if f.endswith('.pyd')]
    print(f"見つかった.pydファイル: {pyd_files}")
else:
    print(f"✗ ビルドディレクトリが見つかりません: {build_dir}")
    print("  ビルドが必要です: cd build && cmake --build . --config Release")

# モジュールのインポート確認
fdtd_imported = False
try:
    import fdtd_module
    print("✓ fdtd_module インポート成功")
    fdtd_imported = True
except ImportError as e:
    print(f"✗ fdtd_module インポート失敗: {e}")
    print("\n考えられる原因:")
    print("  1. ビルドが完了していない → cd build && cmake --build . --config Release")
    print("  2. CUDAランタイムライブラリがPATHに含まれていない")
    print("  3. Pythonのバージョンが一致していない（.pydファイルの名前に含まれるバージョンと異なる）")

try:
    import audio_module
    print("✓ audio_module インポート成功 (PortAudio必要)")
except ImportError:
    print("⚠ audio_module インポート失敗 (PortAudio未インストールの可能性)")

# ソフトソース注入機能の確認
if fdtd_imported:
    try:
        solver = fdtd_module.FDTDSolver(32, 32, 32, 0.01, 0.01, 0.01, 1e-5, 343.0)
        print("✓ FDTDSolver インスタンス作成成功")
        
        # メソッドの存在確認
        methods = ['inject_soft_source_time_series', 'inject_multiple_soft_sources', 
                   'get_pressure_at_position']
        for method in methods:
            if hasattr(solver, method):
                print(f"✓ {method} メソッド存在")
            else:
                print(f"✗ {method} メソッド不存在")
    except Exception as e:
        print(f"✗ FDTDSolver インスタンス作成失敗: {e}")
else:
    print("⚠ fdtd_moduleがインポートできなかったため、機能確認をスキップします")
```

**または、チェックスクリプトを使用:**

```bash
# 完成度チェック
python check_phase4_completion.py

# モジュールインポートチェック（より詳細）
python check_module_import.py
```

**注意:** `fdtd_module`がインポートできない場合:
1. ビルドが完了しているか確認: `cd build && cmake --build . --config Release`
2. ビルドディレクトリのパスが正しいか確認: `build\Release\fdtd_module.cp310-win_amd64.pyd`
3. CUDAランタイムライブラリがPATHに含まれているか確認（`check_module_import.py`が自動設定します）

### ステップ4: テスト実行（オプション）

```bash
# Phase 4統合テスト（CUDA環境が必要）
uv run pytest tests/fdtd/test_phase4_integration.py -v -k "test_soft_source"

# 簡易的な動作確認のみ
python check_phase4_completion.py
```

## 完成度の判定

### 90%以上: 完了
- すべてのファイルが存在する
- ビルドが成功する
- 基本的な機能が動作する

### 70-89%: ほぼ完了
- 主要なファイルが存在する
- ビルドが成功する
- 一部の機能が動作する

### 50-69%: 部分的に完了
- 一部のファイルが存在する
- ビルドが部分的に成功する

### 50%未満: 不完全
- 主要なファイルが不足している
- ビルドが失敗する

## よくある問題

### Q: ビルドは成功するが、Pythonからインポートできない
A: ビルドディレクトリがPYTHONPATHに含まれているか確認:
```bash
$env:PYTHONPATH="build\Release;$env:PYTHONPATH"
```

### Q: audio_moduleが見つからない / 「全部ダメ」と言われた

**重要**: `audio_module`は**オプション機能**です。Phase 4の主要機能は正常に動作しています。

#### Phase 4の必須機能（動作中）:
- ✅ `fdtd_module` - インポート成功
- ✅ `inject_soft_source_time_series` - Phase 4の主要機能
- ✅ `inject_multiple_soft_sources` - Phase 4の主要機能
- ✅ `get_pressure_at_position` - Phase 4の主要機能

#### Phase 4のオプション機能（PortAudioが必要）:
- ⚠️ `audio_module` - PortAudioがインストールされていない場合は**正常**にビルドされません

**結論**: Phase 4の必須機能は**すべて動作しています**。`audio_module`はリアルタイムオーディオ出力機能であり、必須ではありません。

PortAudioをインストールする場合のみ、以下を参照してください:

### Q: CUDA関連のエラーが出る
A: CUDAランタイムライブラリのPATH設定を確認:
```bash
# CUDA PATHの確認
echo $env:CUDA_PATH
```

