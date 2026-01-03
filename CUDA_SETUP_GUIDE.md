# CUDAランタイムライブラリのPATH設定ガイド

## 概要

Pythonバインディングモジュール（`fdtd_module`）がCUDAランタイムライブラリ（`cudart64_*.dll`）を読み込むために、適切なPATH設定が必要です。

## 問題

Pythonモジュールをインポートする際に以下のエラーが発生する場合があります：

```
ImportError: DLL load failed while importing fdtd_module: The specified module could not be found.
```

これは、CUDAランタイムライブラリのDLLが見つからないことが原因です。

## 解決方法

### 方法1: デモスクリプト内で自動設定（推奨）

`demo_task3_2.py`は自動的にCUDAのbinディレクトリをPATHに追加します。この方法が最も簡単です。

**動作確認**:
```bash
python demo_task3_2.py
```

### 方法2: システム環境変数に永続的に追加

#### Windows

1. **環境変数の設定**:
   - 「システムのプロパティ」→「詳細設定」→「環境変数」を開く
   - 「システム環境変数」の「Path」を選択して「編集」
   - 以下のパスを追加:
     ```
     C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin
     ```
   - 注意: インストールされているCUDAバージョンに応じてパスを変更してください

2. **確認**:
   ```powershell
   $env:PATH -split ';' | Select-String "CUDA"
   ```

3. **再起動**:
   - 環境変数の変更を反映するために、コマンドプロンプトやPowerShellを再起動

#### Linux/macOS

```bash
# .bashrc または .zshrc に追加
export PATH=/usr/local/cuda/bin:$PATH
export LD_LIBRARY_PATH=/usr/local/cuda/lib64:$LD_LIBRARY_PATH
```

### 方法3: Pythonスクリプト内で一時的に設定

```python
import os
import sys

# CUDA binディレクトリをPATHに追加
cuda_bin = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin"
if os.path.exists(cuda_bin):
    if sys.platform == 'win32':
        # Python 3.8+ の場合
        if hasattr(os, 'add_dll_directory'):
            os.add_dll_directory(cuda_bin)
        # 環境変数PATHにも追加
        os.environ['PATH'] = cuda_bin + os.pathsep + os.environ.get('PATH', '')
```

### 方法4: DLLをモジュールディレクトリにコピー（非推奨）

```powershell
# CUDAランタイムDLLをコピー
Copy-Item "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin\cudart64_*.dll" -Destination "build\Release\"
```

**注意**: この方法は非推奨です。DLLのバージョン管理が複雑になります。

## 確認方法

### CUDA Toolkitのインストール確認

```powershell
# CUDA_PATH環境変数の確認
$env:CUDA_PATH

# CUDA binディレクトリの存在確認
Test-Path "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin"

# CUDAランタイムDLLの確認
Get-ChildItem "C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin" -Filter "cudart*.dll"
```

### Pythonモジュールの読み込み確認

```python
import sys
import os

# PATH設定（必要に応じて）
cuda_bin = r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin"
if sys.platform == 'win32' and hasattr(os, 'add_dll_directory'):
    os.add_dll_directory(cuda_bin)

# モジュールのインポート
try:
    import fdtd_module
    print("OK: Module loaded successfully")
except ImportError as e:
    print(f"ERROR: {e}")
```

## トラブルシューティング

### 問題1: DLLが見つからない

**症状**: `DLL load failed` エラー

**解決策**:
1. CUDA Toolkitがインストールされているか確認
2. CUDA binディレクトリがPATHに含まれているか確認
3. `demo_task3_2.py`を使用（自動的にPATH設定）

### 問題2: 複数のCUDAバージョンがインストールされている

**症状**: 異なるバージョンのDLLが読み込まれる

**解決策**:
1. ビルド時に使用したCUDAバージョンを確認
2. そのバージョンのbinディレクトリをPATHの先頭に追加

### 問題3: 仮想環境を使用している場合

**症状**: システムのPATH設定が反映されない

**解決策**:
1. 仮想環境内でPATHを設定
2. `demo_task3_2.py`を使用（スクリプト内でPATH設定）

## 推奨設定

最も簡単で確実な方法は、`demo_task3_2.py`を使用することです。このスクリプトは自動的にCUDAランタイムライブラリのPATHを設定します。

```bash
python demo_task3_2.py
```

## 参考情報

- [CUDA Installation Guide](https://docs.nvidia.com/cuda/cuda-installation-guide-microsoft-windows/)
- [Python DLL Loading on Windows](https://docs.python.org/3/library/os.html#os.add_dll_directory)
- [CUDA Runtime API](https://docs.nvidia.com/cuda/cuda-runtime-api/)

