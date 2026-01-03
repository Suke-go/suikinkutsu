#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 4モジュールインポートチェックスクリプト

モジュールが正しくインポートできるかを確認します。
"""

import sys
import os

def setup_cuda_path():
    """CUDAランタイムライブラリのPATH設定"""
    if sys.platform == 'win32':
        cuda_paths = [
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin",
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.0\bin",
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.1\bin",
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin",
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.3\bin",
            r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin",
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
                print(f"[OK] CUDAランタイムパスを追加: {cuda_bin}")
                return True
        
        print("[WARNING] CUDAランタイムライブラリが見つかりませんでした")
        return False
    return True

def check_build_directory():
    """ビルドディレクトリの確認"""
    build_dir = os.path.join(os.getcwd(), 'build', 'Release')
    
    if not os.path.exists(build_dir):
        print(f"[NG] ビルドディレクトリが見つかりません: {build_dir}")
        return False
    
    print(f"[OK] ビルドディレクトリが見つかりました: {build_dir}")
    sys.path.insert(0, build_dir)
    
    # .pydファイルの確認
    pyd_files = [f for f in os.listdir(build_dir) if f.endswith('.pyd')]
    if pyd_files:
        print(f"[OK] .pydファイルが見つかりました: {len(pyd_files)}個")
        for pyd_file in pyd_files:
            print(f"  - {pyd_file}")
    else:
        print("[NG] .pydファイルが見つかりません")
        return False
    
    return True

def check_module_import(module_name, required=True):
    """モジュールのインポート確認"""
    try:
        module = __import__(module_name)
        print(f"[OK] {module_name} インポート成功")
        return True
    except ImportError as e:
        if required:
            print(f"[NG] {module_name} インポート失敗: {e}")
            return False
        else:
            print(f"[SKIP] {module_name} インポート失敗（オプション）: {e}")
            return False
    except Exception as e:
        print(f"[NG] {module_name} インポートエラー: {e}")
        return False

def main():
    """メイン関数"""
    print("=" * 60)
    print("Phase 4 モジュールインポートチェック")
    print("=" * 60)
    
    # CUDA PATH設定
    print("\n[1] CUDAランタイムライブラリのPATH設定")
    print("-" * 60)
    setup_cuda_path()
    
    # ビルドディレクトリ確認
    print("\n[2] ビルドディレクトリの確認")
    print("-" * 60)
    if not check_build_directory():
        print("\n次のステップ:")
        print("  1. ビルドを実行: cd build && cmake .. -DCMAKE_BUILD_TYPE=Release")
        print("  2. ビルド: cmake --build . --config Release")
        return 1
    
    # モジュールインポート確認
    print("\n[3] モジュールのインポート確認")
    print("-" * 60)
    
    success_count = 0
    total_count = 0
    
    # geometry_module (Phase 2)
    total_count += 1
    if check_module_import('geometry_module', required=False):
        success_count += 1
    
    # fdtd_module (Phase 3)
    total_count += 1
    fdtd_ok = check_module_import('fdtd_module', required=True)
    if fdtd_ok:
        success_count += 1
        
        # FDTDSolverのインスタンス作成確認
        print("\n[4] FDTDSolver機能確認")
        print("-" * 60)
        try:
            import fdtd_module
            solver = fdtd_module.FDTDSolver(32, 32, 32, 0.01, 0.01, 0.01, 1e-5, 343.0)
            print("[OK] FDTDSolver インスタンス作成成功")
            
            # Phase 4メソッドの確認
            methods = ['inject_soft_source_time_series', 'inject_multiple_soft_sources', 
                       'get_pressure_at_position']
            for method in methods:
                if hasattr(solver, method):
                    print(f"  [OK] {method} メソッド存在")
                else:
                    print(f"  [NG] {method} メソッド不存在")
        except Exception as e:
            print(f"[NG] FDTDSolver インスタンス作成失敗: {e}")
    
    # audio_module (Phase 4, optional)
    total_count += 1
    if check_module_import('audio_module', required=False):
        success_count += 1
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("チェック結果サマリー")
    print("=" * 60)
    print(f"成功: {success_count}/{total_count}")
    
    if fdtd_ok:
        print("\n[OK] Phase 4の主要機能（fdtd_module）は利用可能です")
        return 0
    else:
        print("\n[NG] fdtd_moduleがインポートできません")
        print("\nトラブルシューティング:")
        print("  1. ビルドが完了しているか確認")
        print("  2. CUDAランタイムライブラリがPATHに含まれているか確認")
        print("  3. Pythonのバージョンが一致しているか確認（.pydファイル名を確認）")
        return 1

if __name__ == "__main__":
    sys.exit(main())

