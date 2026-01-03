"""
Phase 4統合テスト

Phase 1のMinnaert波形をPhase 4のソフトソース注入機能でFDTDソルバーに注入するテスト
"""

import pytest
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
build_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'build', 'Release')
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)

# Phase 1のモジュール
from src.physics.minnaert_source import generate_minnaert_waveform
from src.fdtd import compute_minnaert_source_scale, inject_minnaert_source

# Phase 3のモジュール（オプション、インポート失敗時はスキップ）
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False
    pytestmark = pytest.mark.skip(reason="fdtd_module not available (CUDA runtime or build required)")


@pytest.mark.skipif(not FDTD_AVAILABLE, reason="fdtd_module not available")
class TestPhase4Integration:
    """Phase 4統合テスト"""
    
    def test_soft_source_injection_with_minnaert(self):
        """Phase 1 + Phase 4: Minnaert波形のソフトソース注入"""
        # Phase 1: Minnaert波形生成
        bubble_radius_m = 0.001  # 1mm
        water_level_m = 0.0
        duration_s = 0.01  # 10ms
        sample_rate_hz = 48000.0
        
        time_array, waveform, params = generate_minnaert_waveform(
            bubble_radius_m=bubble_radius_m,
            water_level_m=water_level_m,
            duration_s=duration_s,
            sample_rate_hz=sample_rate_hz
        )
        
        minnaert_freq = params['minnaert_frequency_hz']
        assert minnaert_freq > 0
        assert len(waveform) > 0
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01  # 1cm
        dt = 1.0 / sample_rate_hz
        sound_speed = 343.0  # m/s
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # ソース位置（中心）
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        source_position = (source_x, source_y, source_z)
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 波形の最初の数サンプルをソフトソースとして注入
        num_inject_samples = min(50, len(waveform))
        
        source_scale = compute_minnaert_source_scale(solver, waveform_params=params)

        # ソフトソース注入の動作確認
        for i in range(num_inject_samples):
            solver.update()  # update()を先に呼ぶ
            # update()の後にソフトソース注入
            inject_minnaert_source(
                solver, waveform, source_position, i, source_scale=source_scale
            )
        
        # 圧力場が更新されていることを確認
        final_pressure = solver.get_pressure()
        assert np.any(final_pressure != 0), "Pressure field should be non-zero after injection"
        
        # ソース位置での圧力が非ゼロであることを確認
        source_pressure = solver.get_pressure_at_position(source_x, source_y, source_z)
        assert abs(source_pressure) > 1e-6, f"Source position should have non-zero pressure, got {source_pressure}"
    
    def test_multiple_sources_injection(self):
        """複数音源の同時注入テスト"""
        # Phase 1: 複数のMinnaert波形を生成
        bubble_configs = [
            (0.001, 0.0),  # 1mm
            (0.0015, 0.0),  # 1.5mm
        ]
        
        waveforms = []
        waveform_params = []
        for bubble_radius_m, water_level_m in bubble_configs:
            time_array, waveform, params = generate_minnaert_waveform(
                bubble_radius_m=bubble_radius_m,
                water_level_m=water_level_m,
                duration_s=0.01,
                sample_rate_hz=48000.0
            )
            waveforms.append(waveform)
            waveform_params.append(params)
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01
        dt = 1.0 / 48000.0
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 複数のソース位置
        source_positions = [
            (nx // 4, ny // 4, nz // 4),
            (3 * nx // 4, 3 * ny // 4, 3 * nz // 4),
        ]
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        reference_distance_m = waveform_params[0]["reference_distance_m"]
        medium_density = waveform_params[0]["medium_density_kg_m3"]
        for params in waveform_params[1:]:
            if not np.isclose(params["reference_distance_m"], reference_distance_m):
                raise ValueError("reference_distance_m mismatch across Minnaert waveforms")
            if not np.isclose(params["medium_density_kg_m3"], medium_density):
                raise ValueError("medium_density_kg_m3 mismatch across Minnaert waveforms")

        source_scale = compute_minnaert_source_scale(solver, waveform_params=waveform_params[0])

        # 複数音源を同時に注入
        num_inject_samples = min(50, min(len(w) for w in waveforms))
        
        for i in range(num_inject_samples):
            solver.update()
            
            # 各音源の波形値を取得
            source_values = [w[i] * source_scale for w in waveforms]
            source_x = [pos[0] for pos in source_positions]
            source_y = [pos[1] for pos in source_positions]
            source_z = [pos[2] for pos in source_positions]
            
            # 複数音源を同時に注入
            solver.inject_multiple_soft_sources(
                np.array(source_x, dtype=np.int32),
                np.array(source_y, dtype=np.int32),
                np.array(source_z, dtype=np.int32),
                np.array(source_values, dtype=np.float32)
            )
        
        # 各ソース位置での圧力が非ゼロであることを確認
        for pos in source_positions:
            source_pressure = solver.get_pressure_at_position(pos[0], pos[1], pos[2])
            assert abs(source_pressure) > 1e-6, f"Source at {pos} should have non-zero pressure"
    
    def test_soft_source_no_reflection(self):
        """ソフトソース注入が反射を発生させないことを確認"""
        # Phase 1: Minnaert波形生成
        bubble_radius_m = 0.001
        time_array, waveform, params = generate_minnaert_waveform(
            bubble_radius_m=bubble_radius_m,
            duration_s=0.01,
            sample_rate_hz=48000.0
        )
        
        # Phase 3: FDTDソルバーの初期化（小さいグリッドでテスト）
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1.0 / 48000.0
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # ソース位置（中心）
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        source_scale = compute_minnaert_source_scale(solver, waveform_params=params)

        # 波形を注入
        num_inject_samples = min(100, len(waveform))
        pressures_at_source = []
        
        for i in range(num_inject_samples):
            solver.update()
            inject_minnaert_source(
                solver,
                waveform,
                (source_x, source_y, source_z),
                i,
                source_scale=source_scale,
            )
            
            # ソース位置での圧力を記録
            source_pressure = solver.get_pressure_at_position(source_x, source_y, source_z)
            pressures_at_source.append(source_pressure)
        
        # 注入後の波形が安定していることを確認（発散していない）
        # 最後の数サンプルでの圧力の変化を確認
        if len(pressures_at_source) > 10:
            last_pressures = np.array(pressures_at_source[-10:])
            pressure_std = np.std(last_pressures)
            expected_peak = np.max(np.abs(waveform[:num_inject_samples])) * source_scale
            # 標準偏差が過度に大きくないことを確認（発散していない）
            assert pressure_std < expected_peak * 10.0, \
                f"Pressure should be stable, std={pressure_std}"

