#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 3動作確認スクリプト

fdtd_moduleのインポートと基本的な動作確認を行います。
"""

import sys
import os
import numpy as np

# CUDAランタイムライブラリのPATH設定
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

cuda_bin_found = None
for cuda_bin in cuda_paths:
    if os.path.exists(cuda_bin):
        cuda_bin_found = cuda_bin
        if sys.platform == 'win32':
            if hasattr(os, 'add_dll_directory'):
                os.add_dll_directory(cuda_bin)
            current_path = os.environ.get('PATH', '')
            if cuda_bin not in current_path:
                os.environ['PATH'] = cuda_bin + os.pathsep + current_path
        break

if cuda_bin_found:
    print(f"[OK] CUDA runtime library path set: {cuda_bin_found}")
else:
    print("[WARNING] CUDA bin directory not found. DLL loading may fail.")
    print("  Please ensure CUDA Toolkit is installed and PATH is set correctly.")

# ビルドディレクトリをPythonパスに追加
build_dir = os.path.join(os.path.dirname(__file__), 'build', 'Release')
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)
    print(f"[OK] Build directory added to Python path: {build_dir}")
else:
    print(f"[ERROR] Build directory not found: {build_dir}")
    print("  Please build the project first:")
    print("    cd build")
    print("    cmake ..")
    print("    cmake --build . --config Release")
    sys.exit(1)

# Phase 3のモジュールをインポート
print("\n" + "=" * 60)
print("Phase 3: FDTDソルバーの動作確認")
print("=" * 60)

try:
    import fdtd_module
    print("[OK] fdtd_module imported successfully")
    FDTD_AVAILABLE = True
except ImportError as e:
    print(f"[ERROR] Failed to import fdtd_module: {e}")
    print("\n考えられる原因:")
    print("  1. ビルドが完了していない")
    print("  2. CUDAランタイムライブラリがPATHに含まれていない")
    print("  3. Pythonのバージョンが一致していない")
    FDTD_AVAILABLE = False
    sys.exit(1)

# 基本的な動作確認
if FDTD_AVAILABLE:
    print("\n[テスト1] FDTDSolverのインスタンス作成")
    print("-" * 60)
    try:
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01  # 1cm
        dt = 1.0 / 48000.0  # 48kHz
        sound_speed = 343.0  # m/s
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        print(f"[OK] FDTDSolver created: grid={nx}x{ny}x{nz}, dt={dt:.6f}s")
        
        # グリッドサイズの確認
        grid_size = solver.get_grid_size()
        print(f"[OK] Grid size: {grid_size}")
        assert grid_size == (nx, ny, nz), f"Grid size mismatch: {grid_size} != ({nx}, {ny}, {nz})"
        
    except Exception as e:
        print(f"[ERROR] Failed to create FDTDSolver: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n[テスト2] 圧力場の取得と設定")
    print("-" * 60)
    try:
        # 圧力場の取得
        pressure = solver.get_pressure()
        print(f"[OK] Pressure field shape: {pressure.shape}")
        assert pressure.shape == (nz, ny, nx), f"Shape mismatch: {pressure.shape} != ({nz}, {ny}, {nx})"
        
        # 圧力場の設定
        new_pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(new_pressure)
        print("[OK] Pressure field set successfully")
        
    except Exception as e:
        print(f"[ERROR] Failed to get/set pressure: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n[テスト3] ソース注入")
    print("-" * 60)
    try:
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        source_value = 1.0
        
        solver.inject_source(source_x, source_y, source_z, source_value)
        print(f"[OK] Source injected at ({source_x}, {source_y}, {source_z})")
        
    except Exception as e:
        print(f"[ERROR] Failed to inject source: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n[テスト4] タイムステップ更新")
    print("-" * 60)
    try:
        # 数ステップ更新
        num_steps = 10
        for i in range(num_steps):
            solver.update()
        
        print(f"[OK] Updated {num_steps} time steps successfully")
        
        # 圧力場の確認
        pressure_after = solver.get_pressure()
        pressure_max = np.abs(pressure_after).max()
        print(f"[OK] Max pressure after update: {pressure_max:.6f}")
        
    except Exception as e:
        print(f"[ERROR] Failed to update: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n[テスト5] ガウス分布ソース注入")
    print("-" * 60)
    try:
        solver.inject_source_gaussian(source_x, source_y, source_z, 1.0, sigma=2.0)
        print("[OK] Gaussian source injected successfully")
        
    except Exception as e:
        print(f"[ERROR] Failed to inject Gaussian source: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
    
    print("\n" + "=" * 60)
    print("[OK] すべての基本テストがパスしました！")
    print("=" * 60)
    
    print("\n次のステップ:")
    print("  1. 統合テストの実行: uv run pytest tests/fdtd/test_phase1_phase3_integration.py -v")
    print("  2. デモスクリプトの実行: uv run python demo_phase3_integration.py")

