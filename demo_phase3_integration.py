"""
Phase 3 統合デモスクリプト

Phase 1, Phase 2, Phase 3を統合したエンドツーエンドデモ
"""

import numpy as np
import matplotlib.pyplot as plt
import sys
import os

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
    print(f"OK: CUDA runtime library path set: {cuda_bin_found}")
else:
    print("WARNING: CUDA bin directory not found. DLL loading may fail.")
    print("Please ensure CUDA Toolkit is installed and PATH is set correctly.")

# ビルドディレクトリをPythonパスに追加
build_dir = os.path.join(os.path.dirname(__file__), 'build', 'Release')
if not os.path.exists(build_dir):
    # プロジェクトルートからの相対パスも試す
    build_dir = os.path.join(os.getcwd(), 'build', 'Release')
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)
    print(f"Build directory: {build_dir}")
else:
    print(f"WARNING: Build directory not found: {build_dir}")

# Phase 1のモジュール
from src.physics.minnaert_source import generate_minnaert_waveform
from src.fdtd import compute_minnaert_source_scale

# Phase 2のモジュール
try:
    import geometry_module
    GEOMETRY_AVAILABLE = True
except ImportError as e:
    print(f"ERROR: Failed to import geometry_module: {e}")
    print("\nビルドが必要です:")
    print("  mkdir build")
    print("  cd build")
    print("  cmake ..")
    print("  cmake --build . --config Release")
    GEOMETRY_AVAILABLE = False

# Phase 3のモジュール
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError as e:
    print(f"ERROR: Failed to import fdtd_module: {e}")
    print("\nビルドが必要です:")
    print("  mkdir build")
    print("  cd build")
    print("  cmake ..")
    print("  cmake --build . --config Release")
    FDTD_AVAILABLE = False

# Phase 3.1のモジュール
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter


def demo_phase1_phase3_integration():
    """デモ1: Phase 1 + Phase 3統合（Minnaert波形の注入）"""
    print("\n" + "=" * 60)
    print("デモ1: Phase 1 + Phase 3統合")
    print("=" * 60)
    
    if not FDTD_AVAILABLE:
        print("SKIP: fdtd_module not available")
        return
    
    # Phase 1: Minnaert波形の生成
    bubble_radius_m = 0.0015  # 1.5mm
    water_level_m = 0.0
    duration_s = 0.01
    sample_rate_hz = 48000.0
    
    print(f"\nPhase 1: Minnaert波形の生成")
    print(f"  気泡半径: {bubble_radius_m*1000:.1f} mm")
    print(f"  水位: {water_level_m} m")
    
    time_array, waveform, params = generate_minnaert_waveform(
        bubble_radius_m=bubble_radius_m,
        water_level_m=water_level_m,
        duration_s=duration_s,
        sample_rate_hz=sample_rate_hz
    )
    
    minnaert_freq = params['minnaert_frequency_hz']
    print(f"  Minnaert周波数: {minnaert_freq:.1f} Hz")
    print(f"  波形サンプル数: {len(waveform)}")
    
    # Phase 3: FDTDソルバーの初期化
    nx, ny, nz = 64, 64, 64
    dx = dy = dz = 0.01  # 1cm
    dt = 1.0 / sample_rate_hz
    sound_speed = 343.0
    
    print(f"\nPhase 3: FDTDソルバーの初期化")
    print(f"  グリッドサイズ: {nx} × {ny} × {nz}")
    print(f"  グリッド間隔: {dx*1000:.1f} mm")
    print(f"  タイムステップ: {dt*1e6:.2f} μs")
    
    solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
    source_scale = compute_minnaert_source_scale(solver, waveform_params=params)
    
    # ソース位置
    source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
    print(f"  ソース位置: ({source_x}, {source_y}, {source_z})")
    
    # 初期化
    pressure = np.zeros((nz, ny, nx), dtype=np.float32)
    solver.set_pressure(pressure)
    
    # 波形を時系列で注入
    num_inject_samples = min(100, len(waveform))
    print(f"\n波形注入中... ({num_inject_samples} サンプル)")
    
    for i in range(num_inject_samples):
        source_value = float(waveform[i]) * source_scale
        solver.inject_source(source_x, source_y, source_z, source_value)
        solver.update()
        if (i + 1) % 20 == 0:
            print(f"  サンプル {i + 1}/{num_inject_samples} 完了")
    
    # 追加のステップ
    print("\n音波伝搬シミュレーション中...")
    for step in range(50):
        solver.update()
        if (step + 1) % 10 == 0:
            print(f"  ステップ {step + 1}/50 完了")
    
    # 結果の可視化
    final_pressure = solver.get_pressure()
    
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    
    # 中央スライス（Z=中心）
    center_slice = final_pressure[nz // 2, :, :]
    im1 = axes[0].imshow(center_slice, cmap='RdBu', origin='lower')
    axes[0].set_title(f'Pressure Field (Z = {nz // 2})')
    axes[0].set_xlabel('X')
    axes[0].set_ylabel('Y')
    plt.colorbar(im1, ax=axes[0], label='Pressure')
    
    # 波形の可視化
    axes[1].plot(time_array[:num_inject_samples] * 1000, waveform[:num_inject_samples], 'b-', linewidth=2)
    axes[1].set_xlabel('Time [ms]')
    axes[1].set_ylabel('Amplitude')
    axes[1].set_title(f'Minnaert Waveform ({minnaert_freq:.1f} Hz)')
    axes[1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('phase3_integration_phase1_phase3.png', dpi=150)
    print(f"\nOK: 可視化結果を保存: phase3_integration_phase1_phase3.png")
    plt.close()
    
    # 統計情報
    print("\n結果の統計情報:")
    print(f"  圧力場の最大値: {np.abs(final_pressure).max():.6f}")
    print(f"  圧力場の平均値: {final_pressure.mean():.6f}")
    print(f"  圧力場の標準偏差: {final_pressure.std():.6f}")


def demo_phase2_phase3_integration():
    """デモ2: Phase 2 + Phase 3統合（境界条件の適用）"""
    print("\n" + "=" * 60)
    print("デモ2: Phase 2 + Phase 3統合")
    print("=" * 60)
    
    if not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE):
        print("SKIP: Required modules not available")
        return
    
    # Phase 2: 幾何形状の生成
    grid_size = np.array([64, 64, 64], dtype=np.int32)
    grid_spacing = np.array([0.01, 0.01, 0.01])
    grid_origin = np.array([-0.32, -0.32, -0.32])
    
    center = np.array([0.0, 0.0, 0.0])
    radius = 0.15
    
    print(f"\nPhase 2: 幾何形状の生成")
    print(f"  グリッドサイズ: {grid_size}")
    print(f"  球の中心: {center}")
    print(f"  球の半径: {radius} m")
    
    sdf_grid = geometry_module.generate_sphere_sdf(
        center, radius, grid_size, grid_spacing, grid_origin
    )
    
    boundary_result = geometry_module.classify_boundary_nodes(
        sdf_grid, grid_size, grid_spacing
    )
    boundary_mask = boundary_result['boundary_mask']
    normal_vectors = boundary_result['normal_vectors']
    
    num_boundary_nodes = np.sum(boundary_mask)
    print(f"  境界ノード数: {num_boundary_nodes}")
    
    # Phase 3: FDTDソルバーの初期化
    nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
    dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
    dt = 1e-5
    sound_speed = 343.0
    
    print(f"\nPhase 3: FDTDソルバーの初期化")
    solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
    source_scale = compute_minnaert_source_scale(solver)
    
    # 境界条件の設定
    boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
    normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
    sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
    
    print("  境界条件の設定中...")
    solver.set_boundary_conditions(
        boundary_mask=boundary_mask_3d,
        normal_vectors=normal_vectors_4d,
        sdf_grid=sdf_grid_3d,
        use_dif=False,
        use_ibm=True
    )
    print("  OK: 境界条件を設定しました")
    
    # ソースの注入
    source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
    solver.inject_source_gaussian(source_x, source_y, source_z, 1.0, sigma=3.0)
    print(f"  ソース位置: ({source_x}, {source_y}, {source_z})")
    
    # シミュレーション実行
    print("\nシミュレーション実行中...")
    for step in range(100):
        solver.update()
        if (step + 1) % 20 == 0:
            print(f"  ステップ {step + 1}/100 完了")
    
    # 結果の可視化
    final_pressure = solver.get_pressure()
    
    fig, axes = plt.subplots(1, 3, figsize=(18, 5))
    
    # 中央スライス
    center_slice = final_pressure[nz // 2, :, :]
    im1 = axes[0].imshow(center_slice, cmap='RdBu', origin='lower')
    axes[0].set_title(f'Pressure Field (Z = {nz // 2})')
    axes[0].set_xlabel('X')
    axes[0].set_ylabel('Y')
    plt.colorbar(im1, ax=axes[0], label='Pressure')
    
    # 境界マスク
    boundary_slice = boundary_mask_3d[nz // 2, :, :]
    im2 = axes[1].imshow(boundary_slice, cmap='gray', origin='lower')
    axes[1].set_title(f'Boundary Mask (Z = {nz // 2})')
    axes[1].set_xlabel('X')
    axes[1].set_ylabel('Y')
    plt.colorbar(im2, ax=axes[1], label='Boundary')
    
    # SDF
    sdf_slice = sdf_grid_3d[nz // 2, :, :]
    im3 = axes[2].imshow(sdf_slice, cmap='RdYlBu', origin='lower')
    axes[2].set_title(f'SDF Grid (Z = {nz // 2})')
    axes[2].set_xlabel('X')
    axes[2].set_ylabel('Y')
    plt.colorbar(im3, ax=axes[2], label='SDF')
    
    plt.tight_layout()
    plt.savefig('phase3_integration_phase2_phase3.png', dpi=150)
    print(f"\nOK: 可視化結果を保存: phase3_integration_phase2_phase3.png")
    plt.close()


def demo_full_integration():
    """デモ3: Phase 1 + Phase 2 + Phase 3完全統合"""
    print("\n" + "=" * 60)
    print("デモ3: Phase 1 + Phase 2 + Phase 3完全統合")
    print("=" * 60)
    
    if not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE):
        print("SKIP: Required modules not available")
        return
    
    # Phase 1: Minnaert波形
    bubble_radius_m = 0.002  # 2mm
    time_array, waveform, params = generate_minnaert_waveform(
        bubble_radius_m=bubble_radius_m,
        duration_s=0.01,
        sample_rate_hz=48000.0
    )
    minnaert_freq = params['minnaert_frequency_hz']
    print(f"\nPhase 1: Minnaert波形 ({minnaert_freq:.1f} Hz)")
    
    # Phase 2: 幾何形状
    grid_size = np.array([64, 64, 64], dtype=np.int32)
    grid_spacing = np.array([0.01, 0.01, 0.01])
    grid_origin = np.array([-0.32, -0.32, -0.32])
    
    center = np.array([0.0, 0.0, 0.0])
    radius = 0.15
    
    sdf_grid = geometry_module.generate_sphere_sdf(
        center, radius, grid_size, grid_spacing, grid_origin
    )
    
    boundary_result = geometry_module.classify_boundary_nodes(
        sdf_grid, grid_size, grid_spacing
    )
    boundary_mask = boundary_result['boundary_mask']
    normal_vectors = boundary_result['normal_vectors']
    print(f"Phase 2: 境界条件 ({np.sum(boundary_mask)} 境界ノード)")
    
    # Phase 3.1: IIRフィルタ
    ceramic_params = get_default_ceramic_params()
    filter_b, filter_a, filter_info = design_impedance_filter(
        ceramic_params,
        filter_order=2,
        frequency_range=(100.0, 10000.0),
        num_frequencies=100,
        optimization_method='L-BFGS-B'
    )
    print(f"Phase 3.1: IIRフィルタ (MSE: {filter_info['mse_db']:.2f} dB)")
    
    # Phase 3.2-3.3: FDTDソルバー
    nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
    dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
    dt = 1.0 / 48000.0
    sound_speed = 343.0
    
    solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
    
    # 境界条件の設定（DIF + IBM）
    boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
    normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
    sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
    
    filter_b_array = np.array(filter_b, dtype=np.float32)
    filter_a_array = np.array(filter_a, dtype=np.float32)
    
    solver.set_boundary_conditions(
        boundary_mask=boundary_mask_3d,
        normal_vectors=normal_vectors_4d,
        sdf_grid=sdf_grid_3d,
        filter_b=filter_b_array,
        filter_a=filter_a_array,
        filter_order=2,
        use_dif=True,
        use_ibm=True
    )
    print("Phase 3.2-3.3: FDTDソルバー初期化完了")
    
    # 波形注入とシミュレーション
    source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
    pressure = np.zeros((nz, ny, nx), dtype=np.float32)
    solver.set_pressure(pressure)
    
    num_inject_samples = min(100, len(waveform))
    print(f"\n波形注入中... ({num_inject_samples} サンプル)")
    for i in range(num_inject_samples):
        source_value = float(waveform[i]) * source_scale
        solver.inject_source(source_x, source_y, source_z, source_value)
        solver.update()
    
    print("音波伝搬シミュレーション中...")
    for step in range(50):
        solver.update()
    
    # 結果の可視化
    final_pressure = solver.get_pressure()
    
    fig, axes = plt.subplots(2, 2, figsize=(12, 12))
    
    # 圧力場
    center_slice = final_pressure[nz // 2, :, :]
    im1 = axes[0, 0].imshow(center_slice, cmap='RdBu', origin='lower')
    axes[0, 0].set_title('Pressure Field')
    plt.colorbar(im1, ax=axes[0, 0], label='Pressure')
    
    # 境界マスク
    boundary_slice = boundary_mask_3d[nz // 2, :, :]
    im2 = axes[0, 1].imshow(boundary_slice, cmap='gray', origin='lower')
    axes[0, 1].set_title('Boundary Mask')
    plt.colorbar(im2, ax=axes[0, 1], label='Boundary')
    
    # SDF
    sdf_slice = sdf_grid_3d[nz // 2, :, :]
    im3 = axes[1, 0].imshow(sdf_slice, cmap='RdYlBu', origin='lower')
    axes[1, 0].set_title('SDF Grid')
    plt.colorbar(im3, ax=axes[1, 0], label='SDF')
    
    # 波形
    axes[1, 1].plot(time_array[:num_inject_samples] * 1000, 
                    waveform[:num_inject_samples], 'b-', linewidth=2)
    axes[1, 1].set_xlabel('Time [ms]')
    axes[1, 1].set_ylabel('Amplitude')
    axes[1, 1].set_title(f'Minnaert Waveform ({minnaert_freq:.1f} Hz)')
    axes[1, 1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.savefig('phase3_integration_full.png', dpi=150)
    print(f"\nOK: 可視化結果を保存: phase3_integration_full.png")
    plt.close()
    
    print("\n結果の統計情報:")
    print(f"  圧力場の最大値: {np.abs(final_pressure).max():.6f}")
    print(f"  圧力場の平均値: {final_pressure.mean():.6f}")
    print(f"  圧力場の標準偏差: {final_pressure.std():.6f}")


def main():
    """メインデモ"""
    print("\n" + "=" * 60)
    print("Phase 3 統合デモ")
    print("=" * 60)
    
    try:
        # デモ1: Phase 1 + Phase 3
        demo_phase1_phase3_integration()
        
        # デモ2: Phase 2 + Phase 3
        demo_phase2_phase3_integration()
        
        # デモ3: 完全統合
        demo_full_integration()
        
        print("\n" + "=" * 60)
        print("OK: すべてのデモが完了しました")
        print("=" * 60)
        print("\n生成されたファイル:")
        print("  - phase3_integration_phase1_phase3.png")
        print("  - phase3_integration_phase2_phase3.png")
        print("  - phase3_integration_full.png")
        
    except Exception as e:
        print(f"\nERROR: エラーが発生しました: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

