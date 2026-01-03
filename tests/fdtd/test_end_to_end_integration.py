"""
Phase 1 + Phase 2 + Phase 3 エンドツーエンド統合テスト

全モジュールを統合したエンドツーエンドテスト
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

# Phase 2のモジュール（オプション）
try:
    import geometry_module
    GEOMETRY_AVAILABLE = True
except ImportError:
    GEOMETRY_AVAILABLE = False

# Phase 3のモジュール（オプション）
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False

# Phase 3.1のモジュール
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter

# スキップ条件
pytestmark = pytest.mark.skipif(
    not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE),
    reason="Required modules not available (CUDA runtime or build required)"
)


@pytest.mark.skipif(not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE),
                    reason="Required modules not available")
class TestEndToEndIntegration:
    """Phase 1 + Phase 2 + Phase 3 エンドツーエンド統合テスト"""
    
    def test_full_pipeline(self):
        """完全なパイプラインのテスト"""
        # Phase 1: Minnaert波形の生成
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
        assert minnaert_freq > 0
        
        # Phase 2: 幾何形状の生成（球面SDF）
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
        
        # Phase 3.1: IIRフィルタ係数の設計
        ceramic_params = get_default_ceramic_params()
        filter_b, filter_a, filter_info = design_impedance_filter(
            ceramic_params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=100,
            optimization_method='L-BFGS-B'
        )
        
        assert filter_info['is_stable'], "Filter should be stable"
        
        # Phase 3.2-3.3: FDTDソルバーの初期化と境界条件の設定
        nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
        dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
        dt = 1.0 / sample_rate_hz
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        source_scale = compute_minnaert_source_scale(solver, waveform_params=params)
        
        # 境界条件の設定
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
        
        # Phase 1の波形をPhase 3のソルバーに注入
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        
        # 初期化
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 波形を時系列で注入
        num_inject_samples = min(100, len(waveform))
        for i in range(num_inject_samples):
            source_value = float(waveform[i]) * source_scale
            solver.inject_source(source_x, source_y, source_z, source_value)
            solver.update()
        
        # 追加のステップを実行（伝搬と反射の確認）
        for _ in range(50):
            solver.update()
        
        # 結果の確認
        final_pressure = solver.get_pressure()
        assert not np.allclose(final_pressure, 0.0), "Pressure field should have changed"
        
        # 圧力場の統計情報
        pressure_max = np.abs(final_pressure).max()
        assert pressure_max > 0, "Pressure field should have non-zero values"
        
        # 境界付近での反射の確認
        boundary_indices = np.where(boundary_mask_3d)
        if len(boundary_indices[0]) > 0:
            boundary_pressures = final_pressure[boundary_indices]
            # 境界ノードで圧力が存在することを確認（反射の証拠）
            assert not np.allclose(boundary_pressures, 0.0, atol=1e-6), \
                "Boundary nodes should have non-zero pressure after reflection"
    
    def test_multiple_bubbles_with_boundary(self):
        """複数の気泡と境界条件を含む統合テスト"""
        # Phase 1: 複数の気泡波形
        bubble_configs = [
            (0.001, 0.0),  # 1mm
            (0.002, 0.0),  # 2mm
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
        
        # Phase 2: 幾何形状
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
        
        # Phase 3: FDTDソルバー
        nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
        dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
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
        
        # 境界条件の設定
        boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
        normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
        sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
        
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask_3d,
            normal_vectors=normal_vectors_4d,
            sdf_grid=sdf_grid_3d,
            use_dif=False,
            use_ibm=True
        )
        
        # 複数のソース位置
        source_positions = [
            (nx // 4, ny // 4, nz // 4),
            (3 * nx // 4, 3 * ny // 4, 3 * nz // 4),
        ]
        
        # 初期化
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 複数のソースを時系列で注入
        num_steps = min(50, len(waveforms[0][0]))
        for step in range(num_steps):
            for i, (waveform, _) in enumerate(waveforms):
                if step < len(waveform):
                    source_x, source_y, source_z = source_positions[i]
                    source_value = float(waveform[step]) * source_scale
                    solver.inject_source(source_x, source_y, source_z, source_value)
            solver.update()
        
        # 追加のステップ
        for _ in range(50):
            solver.update()
        
        # 結果の確認
        final_pressure = solver.get_pressure()
        assert not np.allclose(final_pressure, 0.0), "Pressure field should have changed"
        
        # 複数のソース位置で圧力が存在することを確認
        for source_x, source_y, source_z in source_positions:
            source_pressure = final_pressure[source_z, source_y, source_x]
            assert not np.isclose(source_pressure, 0.0, atol=1e-6), \
                f"Pressure should be non-zero at source position ({source_x}, {source_y}, {source_z})"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

