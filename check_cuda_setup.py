"""
CUDA環境設定の確認スクリプト

このスクリプトは、CUDA Toolkitのインストール状況と
Pythonモジュールの読み込みに必要な設定を確認します。
"""

import os
import sys

def check_cuda_installation():
    """CUDA Toolkitのインストール状況を確認"""
    print("=" * 60)
    print("CUDA環境設定の確認")
    print("=" * 60)
    
    # CUDA_PATH環境変数の確認
    cuda_path = os.environ.get('CUDA_PATH', None)
    if cuda_path:
        print(f"\n[OK] CUDA_PATH環境変数: {cuda_path}")
    else:
        print("\n[NG] CUDA_PATH環境変数が設定されていません")
    
    # 一般的なCUDAインストールパス
    common_paths = [
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.0",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.1",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.3",
        r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4",
    ]
    
    # 環境変数から取得したパスを先頭に追加
    if cuda_path and os.path.exists(cuda_path):
        common_paths.insert(0, cuda_path)
    
    print("\nCUDA Toolkitのインストール確認:")
    found_cuda = False
    for cuda_path in common_paths:
        if os.path.exists(cuda_path):
            found_cuda = True
            print(f"  [OK] 見つかりました: {cuda_path}")
            
            # binディレクトリの確認
            bin_path = os.path.join(cuda_path, 'bin')
            if os.path.exists(bin_path):
                print(f"    [OK] binディレクトリ: {bin_path}")
                
                # CUDAランタイムDLLの確認
                dll_files = [f for f in os.listdir(bin_path) if f.startswith('cudart') and f.endswith('.dll')]
                if dll_files:
                    print(f"    [OK] CUDAランタイムDLL: {len(dll_files)}個見つかりました")
                    for dll in dll_files[:3]:  # 最初の3つを表示
                        print(f"      - {dll}")
                else:
                    print(f"    [NG] CUDAランタイムDLLが見つかりません")
            else:
                print(f"    [NG] binディレクトリが見つかりません")
            
            # バージョン情報の確認
            version_file = os.path.join(cuda_path, 'version.json')
            if os.path.exists(version_file):
                try:
                    import json
                    with open(version_file, 'r') as f:
                        version_info = json.load(f)
                    if 'cuda' in version_info:
                        print(f"    [OK] CUDAバージョン: {version_info['cuda']['version']}")
                except:
                    pass
            break
    
    if not found_cuda:
        print("  [NG] CUDA Toolkitが見つかりません")
        print("\n  インストール方法:")
        print("  https://developer.nvidia.com/cuda-downloads")
    
    return found_cuda

def check_python_module():
    """Pythonモジュールの読み込み確認"""
    print("\n" + "=" * 60)
    print("Pythonモジュールの読み込み確認")
    print("=" * 60)
    
    # ビルドディレクトリの確認
    build_dir = os.path.join(os.path.dirname(__file__), 'build', 'Release')
    if os.path.exists(build_dir):
        print(f"\n[OK] ビルドディレクトリ: {build_dir}")
        sys.path.insert(0, build_dir)
        
        # モジュールファイルの確認
        module_files = [f for f in os.listdir(build_dir) if f.startswith('fdtd_module') and f.endswith('.pyd')]
        if module_files:
            print(f"  [OK] Pythonモジュール: {len(module_files)}個見つかりました")
            for mod in module_files:
                print(f"    - {mod}")
        else:
            print(f"  [NG] Pythonモジュールが見つかりません")
            print(f"    ビルドが必要です: cmake --build . --config Release")
    else:
        print(f"\n[NG] ビルドディレクトリが見つかりません: {build_dir}")
        print(f"  ビルドが必要です: mkdir build && cd build && cmake .. && cmake --build . --config Release")
        return False
    
    # モジュールのインポート試行
    print("\nモジュールのインポート試行:")
    try:
        import fdtd_module
        print("  [OK] fdtd_module のインポートに成功しました")
        return True
    except ImportError as e:
        print(f"  [NG] fdtd_module のインポートに失敗しました: {e}")
        print("\n  考えられる原因:")
        print("  1. CUDAランタイムライブラリがPATHに含まれていない")
        print("  2. ビルドが完了していない")
        print("  3. 依存するDLLが見つからない")
        return False

def check_path_setting():
    """PATH設定の確認"""
    print("\n" + "=" * 60)
    print("PATH設定の確認")
    print("=" * 60)
    
    current_path = os.environ.get('PATH', '')
    path_dirs = current_path.split(os.pathsep)
    
    # CUDA関連のPATHを検索
    cuda_paths_in_path = [p for p in path_dirs if 'CUDA' in p and 'bin' in p]
    
    if cuda_paths_in_path:
        print("\n[OK] PATHにCUDA binディレクトリが含まれています:")
        for p in cuda_paths_in_path:
            print(f"  - {p}")
    else:
        print("\n[NG] PATHにCUDA binディレクトリが含まれていません")
        print("  推奨: demo_task3_2.pyを使用（自動的にPATH設定）")

def main():
    """メイン関数"""
    print("\n" + "=" * 60)
    print("CUDA環境設定確認ツール")
    print("=" * 60)
    
    # CUDAインストールの確認
    cuda_installed = check_cuda_installation()
    
    # PATH設定の確認
    check_path_setting()
    
    # Pythonモジュールの確認
    module_loaded = check_python_module()
    
    # 総合評価
    print("\n" + "=" * 60)
    print("総合評価")
    print("=" * 60)
    
    if cuda_installed and module_loaded:
        print("\n[OK] すべての設定が正しく行われています")
        print("  demo_task3_2.py を実行できます")
    elif cuda_installed:
        print("\n[WARNING] CUDAはインストールされていますが、モジュールの読み込みに失敗しています")
        print("  解決策:")
        print("  1. demo_task3_2.pyを使用（自動的にPATH設定）")
        print("  2. システム環境変数PATHにCUDA binディレクトリを追加")
    else:
        print("\n[NG] CUDA Toolkitがインストールされていないか、見つかりません")
        print("  インストール方法: https://developer.nvidia.com/cuda-downloads")

if __name__ == "__main__":
    main()

