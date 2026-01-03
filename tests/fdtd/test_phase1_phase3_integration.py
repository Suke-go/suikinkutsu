"""
Phase 1 + Phase 3統合テスト

Phase 1のMinnaert波形をPhase 3のFDTDソルバーに注入するテスト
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
from src.fdtd import compute_minnaert_source_scale

# Phase 3のモジュール（オプション、インポート失敗時はスキップ）
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False
    pytestmark = pytest.mark.skip(reason="fdtd_module not available (CUDA runtime or build required)")


@pytest.mark.skipif(not FDTD_AVAILABLE, reason="fdtd_module not available")
class TestPhase1Phase3Integration:
    """Phase 1 + Phase 3統合テスト"""
    
    def test_minnaert_waveform_injection(self):
        """Minnaert波形をFDTDソルバーに注入するテスト"""
        # Phase 1: Minnaert波形の生成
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
        
        # 波形の妥当性チェック
        assert len(waveform) > 0
        assert len(time_array) == len(waveform)
        assert params['minnaert_frequency_hz'] > 0
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01  # 1cm
        dt = 1.0 / sample_rate_hz  # サンプリングレートに合わせる
        sound_speed = 343.0  # m/s
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        source_scale = compute_minnaert_source_scale(solver, waveform_params=params)
        
        # ソース位置（中心）
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        
        # 波形の最初の数サンプルを注入
        num_inject_samples = min(10, len(waveform))
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 波形を時系列で注入
        for i in range(num_inject_samples):
            source_value = float(waveform[i]) * source_scale
            solver.inject_source(source_x, source_y, source_z, source_value)
            solver.update()
        
        # 圧力場が変化していることを確認
        final_pressure = solver.get_pressure()
        assert not np.allclose(final_pressure, 0.0), "Pressure field should have changed"
        
        # 圧力場の統計情報
        pressure_max = np.abs(final_pressure).max()
        assert pressure_max > 0, "Pressure field should have non-zero values"
    
    def test_gaussian_source_with_minnaert_frequency(self):
        """Minnaert周波数に基づくガウス分布ソースの注入"""
        # Phase 1: Minnaert周波数の計算
        bubble_radius_m = 0.002  # 2mm
        time_array, waveform, params = generate_minnaert_waveform(
            bubble_radius_m=bubble_radius_m,
            duration_s=0.01,
            sample_rate_hz=48000.0
        )
        
        minnaert_freq = params['minnaert_frequency_hz']
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        source_scale = compute_minnaert_source_scale(solver, waveform_params=params)
        
        # ガウス分布ソースの注入（Minnaert周波数に基づく振幅）
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        source_amplitude = float(np.abs(waveform).max()) * source_scale
        sigma = 2.0
        
        solver.inject_source_gaussian(source_x, source_y, source_z, source_amplitude, sigma)
        
        # 数ステップ実行
        for _ in range(50):
            solver.update()
        
        # 圧力場の確認
        pressure = solver.get_pressure()
        assert not np.allclose(pressure, 0.0), "Pressure field should have changed"
        
        # 音波が伝搬していることを確認（中心から離れた位置でも圧力が変化）
        center_pressure = pressure[nz // 2, ny // 2, nx // 2]
        edge_pressure = pressure[nz // 2, ny // 2, nx // 4]
        
        # 中心と端で圧力が異なることを確認（伝搬の証拠）
        assert not np.isclose(center_pressure, edge_pressure, atol=1e-6), \
            "Wave should propagate from center to edge"
    
    def test_multiple_bubble_sources(self):
        """複数の気泡音源の同時注入"""
        # Phase 1: 複数の気泡波形を生成
        bubble_configs = [
            (0.001, 0.0),  # 1mm, 水位0m
            (0.002, 0.0),  # 2mm, 水位0m
        ]
        
        waveforms = []
        for bubble_radius_m, water_level_m in bubble_configs:
            _, waveform, params = generate_minnaert_waveform(
                bubble_radius_m=bubble_radius_m,
                water_level_m=water_level_m,
                duration_s=0.01,
                sample_rate_hz=48000.0
            )
            waveforms.append((waveform, params))
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        reference_distance_m = waveforms[0][1]["reference_distance_m"]
        medium_density = waveforms[0][1]["medium_density_kg_m3"]
        for _, params in waveforms[1:]:
            if not np.isclose(params["reference_distance_m"], reference_distance_m):
                raise ValueError("reference_distance_m mismatch across Minnaert waveforms")
            if not np.isclose(params["medium_density_kg_m3"], medium_density):
                raise ValueError("medium_density_kg_m3 mismatch across Minnaert waveforms")

        source_scale = compute_minnaert_source_scale(solver, waveform_params=waveforms[0][1])
        
        # 複数のソース位置
        source_positions = [
            (nx // 4, ny // 4, nz // 4),
            (3 * nx // 4, 3 * ny // 4, 3 * nz // 4),
        ]
        
        # 初期化
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 複数のソースを同時に注入
        num_steps = min(20, len(waveforms[0][0]))
        for step in range(num_steps):
            for i, (waveform, _) in enumerate(waveforms):
                if step < len(waveform):
                    source_x, source_y, source_z = source_positions[i]
                    source_value = float(waveform[step]) * source_scale
                    solver.inject_source(source_x, source_y, source_z, source_value)
            solver.update()
        
        # 圧力場の確認
        final_pressure = solver.get_pressure()
        assert not np.allclose(final_pressure, 0.0), "Pressure field should have changed"
        
        # 複数のソース位置で圧力が存在することを確認
        for source_x, source_y, source_z in source_positions:
            source_pressure = final_pressure[source_z, source_y, source_x]
            assert not np.isclose(source_pressure, 0.0, atol=1e-6), \
                f"Pressure should be non-zero at source position ({source_x}, {source_y}, {source_z})"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

