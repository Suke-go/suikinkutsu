#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
test_full_pipelineのNaN問題を詳しく検証するスクリプト
"""

import numpy as np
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

for cuda_bin in cuda_paths:
    if os.path.exists(cuda_bin):
        if sys.platform == 'win32':
            if hasattr(os, 'add_dll_directory'):
                os.add_dll_directory(cuda_bin)
            current_path = os.environ.get('PATH', '')
            if cuda_bin not in current_path:
                os.environ['PATH'] = cuda_bin + os.pathsep + current_path
        break

# ビルドディレクトリをPythonパスに追加
build_dir = os.path.join(os.path.dirname(__file__), 'build', 'Release')
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)

# モジュールのインポート
from src.physics.minnaert_source import generate_minnaert_waveform
from src.fdtd import compute_minnaert_source_scale
import geometry_module
import fdtd_module
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter

print("=" * 60)
print("NaN問題の詳細検証")
print("=" * 60)

# Phase 1: Minnaert波形の生成
print("\n[Phase 1] Minnaert波形の生成")
bubble_radius_m = 0.0015  # 1.5mm
water_level_m = 0.0
duration_s = 0.01
sample_rate_hz = 48000.0

time_array, waveform, params = generate_minnaert_waveform(
    bubble_radius_m=bubble_radius_m,
    water_level_m=water_level_m,
    duration_s=duration_s,
    sample_rate_hz=sample_rate_hz
)

minnaert_freq = params['minnaert_frequency_hz']
print(f"  Minnaert周波数: {minnaert_freq:.2f} Hz")
print(f"  波形長: {len(waveform)} サンプル")
print(f"  波形範囲: [{waveform.min():.6f}, {waveform.max():.6f}]")
print(f"  NaNチェック: {np.isnan(waveform).any()}")

# Phase 2: 幾何形状の生成
print("\n[Phase 2] 幾何形状の生成")
grid_size = np.array([64, 64, 64], dtype=np.int32)
grid_spacing = np.array([0.01, 0.01, 0.01])
grid_origin = np.array([-0.32, -0.32, -0.32])

center = np.array([0.0, 0.0, 0.0])
radius = 0.15

sdf_grid = geometry_module.generate_sphere_sdf(
    center, radius, grid_size, grid_spacing, grid_origin
)

boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
    sdf_grid, grid_size, grid_spacing
)

print(f"  SDF範囲: [{sdf_grid.min():.6f}, {sdf_grid.max():.6f}]")
print(f"  SDF NaNチェック: {np.isnan(sdf_grid).any()}")
print(f"  境界ノード数: {boundary_mask.sum()}")
print(f"  法線ベクトル範囲: [{normal_vectors.min():.6f}, {normal_vectors.max():.6f}]")
print(f"  法線ベクトル NaNチェック: {np.isnan(normal_vectors).any()}")

# 法線ベクトルの長さをチェック
normal_vectors_3d = normal_vectors.reshape(*grid_size, 3)
normal_lengths = np.linalg.norm(normal_vectors_3d, axis=3)
boundary_indices = np.where(boundary_mask.reshape(grid_size))
if len(boundary_indices[0]) > 0:
    boundary_normal_lengths = normal_lengths[boundary_indices]
    print(f"  境界ノードでの法線ベクトル長さ範囲: [{boundary_normal_lengths.min():.6f}, {boundary_normal_lengths.max():.6f}]")
    print(f"  ゼロに近い法線ベクトル数 (< 1e-6): {(boundary_normal_lengths < 1e-6).sum()}")

# Phase 3.1: IIRフィルタ係数の設計
print("\n[Phase 3.1] IIRフィルタ係数の設計")
ceramic_params = get_default_ceramic_params()
filter_b, filter_a, filter_info = design_impedance_filter(
    ceramic_params,
    filter_order=2,
    frequency_range=(100.0, 10000.0),
    num_frequencies=100,
    optimization_method='L-BFGS-B'
)

print(f"  フィルタ安定性: {filter_info['is_stable']}")
print(f"  filter_b: {filter_b}")
print(f"  filter_a: {filter_a}")
print(f"  filter_b NaNチェック: {np.isnan(filter_b).any()}")
print(f"  filter_a NaNチェック: {np.isnan(filter_a).any()}")

# Phase 3.2-3.3: FDTDソルバーの初期化
print("\n[Phase 3.2-3.3] FDTDソルバーの初期化")
nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
dt = 1.0 / sample_rate_hz
sound_speed = 343.0

print(f"  グリッドサイズ: {nx}x{ny}x{nz}")
print(f"  グリッド間隔: dx={dx}, dy={dy}, dz={dz}")
print(f"  タイムステップ: dt={dt:.6f} s")
print(f"  音速: {sound_speed} m/s")
print(f"  CFL条件: c*dt/dx = {sound_speed * dt / dx:.6f} (should be < 1.0)")

solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)

# 境界条件の設定
print("\n[境界条件の設定]")
boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)

filter_b_array = np.array(filter_b, dtype=np.float32)
filter_a_array = np.array(filter_a, dtype=np.float32)

print(f"  boundary_mask_3d shape: {boundary_mask_3d.shape}")
print(f"  normal_vectors_4d shape: {normal_vectors_4d.shape}")
print(f"  sdf_grid_3d shape: {sdf_grid_3d.shape}")
print(f"  filter_b_array: {filter_b_array}")
print(f"  filter_a_array: {filter_a_array}")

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

source_scale = compute_minnaert_source_scale(solver, waveform_params=params)

# 初期化
print("\n[初期化]")
pressure = np.zeros((nz, ny, nx), dtype=np.float32)
solver.set_pressure(pressure)
print(f"  初期圧力場: すべてゼロ")

# ステップごとに監視
print("\n[ステップごとの監視]")
source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
print(f"  ソース位置: ({source_x}, {source_y}, {source_z})")

num_inject_samples = min(100, len(waveform))
print(f"  注入サンプル数: {num_inject_samples}")

nan_detected_step = None
nan_count_history = []

for i in range(num_inject_samples):
    source_value = float(waveform[i]) * source_scale
    solver.inject_source(source_x, source_y, source_z, source_value)
    solver.update()
    
    # 圧力場をチェック
    pressure_check = solver.get_pressure()
    nan_count = np.isnan(pressure_check).sum()
    nan_count_history.append(nan_count)
    
    if nan_count > 0 and nan_detected_step is None:
        nan_detected_step = i
        print(f"  [WARNING] Step {i}: NaN検出! (NaN数: {nan_count})")
        print(f"    ソース値: {source_value:.6f}")
        print(f"    圧力範囲: [{np.nanmin(pressure_check):.6f}, {np.nanmax(pressure_check):.6f}]")
        
        # NaNの位置を特定
        nan_indices = np.where(np.isnan(pressure_check))
        print(f"    NaN位置数: {len(nan_indices[0])}")
        if len(nan_indices[0]) > 0:
            print(f"    NaN位置の最初の10個: z={nan_indices[0][:10]}, y={nan_indices[1][:10]}, x={nan_indices[2][:10]}")
            
            # 境界ノードとの関係をチェック
            nan_boundary_count = 0
            for idx in range(min(10, len(nan_indices[0]))):
                z, y, x = nan_indices[0][idx], nan_indices[1][idx], nan_indices[2][idx]
                if boundary_mask_3d[z, y, x]:
                    nan_boundary_count += 1
            print(f"    NaNのうち境界ノード数: {nan_boundary_count}/10")

# 追加のステップ
print("\n[追加ステップの実行]")
for step in range(50):
    solver.update()
    
    pressure_check = solver.get_pressure()
    nan_count = np.isnan(pressure_check).sum()
    
    if step < 10 or step % 10 == 0:
        pressure_max = np.nanmax(np.abs(pressure_check))
        print(f"  Step {num_inject_samples + step}: NaN数={nan_count}, 最大圧力={pressure_max:.6f}")

# 最終結果
print("\n[最終結果]")
final_pressure = solver.get_pressure()
final_nan_count = np.isnan(final_pressure).sum()
final_nan_ratio = final_nan_count / final_pressure.size * 100

print(f"  最終NaN数: {final_nan_count} / {final_pressure.size} ({final_nan_ratio:.2f}%)")
print(f"  最終圧力範囲: [{np.nanmin(final_pressure):.6f}, {np.nanmax(final_pressure):.6f}]")
print(f"  最終圧力の統計: mean={np.nanmean(final_pressure):.6f}, std={np.nanstd(final_pressure):.6f}")

if final_nan_count > 0:
    print("\n[NaNの詳細分析]")
    nan_indices = np.where(np.isnan(final_pressure))
    print(f"  NaN位置数: {len(nan_indices[0])}")
    
    # 境界ノードとの関係
    nan_boundary_count = 0
    nan_interior_count = 0
    for idx in range(len(nan_indices[0])):
        z, y, x = nan_indices[0][idx], nan_indices[1][idx], nan_indices[2][idx]
        if boundary_mask_3d[z, y, x]:
            nan_boundary_count += 1
        else:
            nan_interior_count += 1
    print(f"  NaNのうち境界ノード: {nan_boundary_count}")
    print(f"  NaNのうち内部ノード: {nan_interior_count}")
    
    # ソース位置との関係
    nan_near_source = 0
    for idx in range(len(nan_indices[0])):
        z, y, x = nan_indices[0][idx], nan_indices[1][idx], nan_indices[2][idx]
        dist = np.sqrt((x - source_x)**2 + (y - source_y)**2 + (z - source_z)**2)
        if dist < 5:
            nan_near_source += 1
    print(f"  ソース近傍(距離<5)のNaN数: {nan_near_source}")

print("\n" + "=" * 60)
if final_nan_count > 0:
    print("結論: NaNが検出されました")
    if nan_detected_step is not None:
        print(f"  最初のNaN検出: ステップ {nan_detected_step}")
else:
    print("結論: NaNは検出されませんでした")
print("=" * 60)

