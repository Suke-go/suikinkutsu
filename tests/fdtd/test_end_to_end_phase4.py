"""
Phase 4エンドツーエンド統合テスト

Phase 1-4の全モジュールを統合したエンドツーエンドテスト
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

# Phase 2のモジュール
try:
    import geometry_module
    GEOMETRY_AVAILABLE = True
except ImportError:
    GEOMETRY_AVAILABLE = False

# Phase 3のモジュール
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False

# Phase 3.1のモジュール
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter

# Phase 4のモジュール
try:
    import audio_module
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False

# スキップ条件
pytestmark = pytest.mark.skipif(
    not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE),
    reason="Required modules not available (CUDA runtime or build required)"
)


@pytest.mark.skipif(not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE),
                    reason="Required modules not available")
class TestEndToEndPhase4:
    """Phase 1-4エンドツーエンド統合テスト"""
    
    def test_phase1_to_phase4_integration(self):
        """Phase 1-4の完全統合テスト（球面SDFを使用）"""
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
        
        # Phase 2: 幾何形状（球面SDFを使用）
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
        
        # Phase 3.2-3.3: FDTDソルバーの初期化と境界条件設定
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
        
        solver.set_boundary_conditions(
            boundary_mask_3d,
            normal_vectors_4d,
            sdf_grid_3d,
            filter_b,
            filter_a,
            filter_order=2,
            use_dif=True,
            use_ibm=True
        )
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # Phase 4: ソフトソース注入とリスナー収音
        source_x, source_y, source_z = nx // 4, ny // 4, nz // 4
        source_position = (source_x, source_y, source_z)
        
        listener_x, listener_y, listener_z = 3 * nx // 4, 3 * ny // 4, 3 * nz // 4
        
        # 波形の最初の数サンプルを注入してシミュレーションを実行
        num_inject_samples = min(100, len(waveform))
        listener_pressures = []
        
        for i in range(num_inject_samples):
            # FDTD更新
            solver.update()
            
            # Phase 4: ソフトソース注入（update()の後に実行）
            inject_minnaert_source(
                solver, waveform, source_position, i, source_scale=source_scale
            )
            
            # リスナー位置での圧力を記録
            listener_pressure = solver.get_pressure_at_position(listener_x, listener_y, listener_z)
            listener_pressures.append(listener_pressure)
        
        # 検証: リスナー位置での圧力が非ゼロであること
        assert np.any(np.abs(listener_pressures) > 1e-6), \
            "Listener position should receive pressure waves"
        
        # 検証: 圧力の時間変化が適切であること
        listener_pressures_array = np.array(listener_pressures)
        max_pressure = np.max(np.abs(listener_pressures_array))
        assert max_pressure > 1e-6, f"Maximum pressure should be non-zero, got {max_pressure}"
    
    def test_multiple_sources_with_boundary(self):
        """複数音源と境界条件を含む統合テスト"""
        # Phase 1: 複数のMinnaert波形
        bubble_configs = [
            (0.001, 0.0),   # 1mm
            (0.0015, 0.0),  # 1.5mm
            (0.002, 0.0),   # 2mm
        ]
        
        waveforms = []
        waveform_params = []
        for bubble_radius_m, water_level_m in bubble_configs:
            _, waveform, params = generate_minnaert_waveform(
                bubble_radius_m=bubble_radius_m,
                water_level_m=water_level_m,
                duration_s=0.01,
                sample_rate_hz=48000.0
            )
            waveforms.append(waveform)
            waveform_params.append(params)
        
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
        dt = 1.0 / 48000.0
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        reference_distance_m = waveform_params[0]["reference_distance_m"]
        medium_density = waveform_params[0]["medium_density_kg_m3"]
        for params in waveform_params[1:]:
            if not np.isclose(params["reference_distance_m"], reference_distance_m):
                raise ValueError("reference_distance_m mismatch across Minnaert waveforms")
            if not np.isclose(params["medium_density_kg_m3"], medium_density):
                raise ValueError("medium_density_kg_m3 mismatch across Minnaert waveforms")

        source_scale = compute_minnaert_source_scale(solver, waveform_params=waveform_params[0])
        
        # 境界条件の設定
        boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
        normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
        sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
        
        ceramic_params = get_default_ceramic_params()
        filter_b, filter_a, _ = design_impedance_filter(
            ceramic_params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=100
        )
        
        solver.set_boundary_conditions(
            boundary_mask_3d,
            normal_vectors_4d,
            sdf_grid_3d,
            filter_b,
            filter_a,
            filter_order=2,
            use_dif=True,
            use_ibm=True
        )
        
        # 初期圧力場をゼロに設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # 複数のソース位置
        source_positions = [
            (nx // 4, ny // 4, nz // 4),
            (nx // 2, ny // 4, nz // 4),
            (3 * nx // 4, ny // 4, nz // 4),
        ]
        
        # Phase 4: 複数音源の同時注入
        num_inject_samples = min(100, min(len(w) for w in waveforms))
        listener_positions = [
            (nx // 4, 3 * ny // 4, nz // 2),
            (nx // 2, 3 * ny // 4, nz // 2),
        ]
        
        all_listener_pressures = []
        
        for i in range(num_inject_samples):
            # FDTD更新
            solver.update()
            
            # 各音源の波形値を取得
            source_values = [w[i] * source_scale for w in waveforms[:len(source_positions)]]
            source_x = [pos[0] for pos in source_positions]
            source_y = [pos[1] for pos in source_positions]
            source_z = [pos[2] for pos in source_positions]
            
            # 複数音源を同時に注入（update()の後に実行）
            solver.inject_multiple_soft_sources(
                np.array(source_x, dtype=np.int32),
                np.array(source_y, dtype=np.int32),
                np.array(source_z, dtype=np.int32),
                np.array(source_values, dtype=np.float32)
            )
            
            # 各リスナー位置での圧力を記録
            listener_pressures = []
            for listener_pos in listener_positions:
                pressure = solver.get_pressure_at_position(
                    listener_pos[0], listener_pos[1], listener_pos[2]
                )
                listener_pressures.append(pressure)
            all_listener_pressures.append(listener_pressures)
        
        # 検証: 各リスナー位置での圧力が非ゼロであること
        all_listener_pressures_array = np.array(all_listener_pressures)
        for listener_idx in range(len(listener_positions)):
            listener_pressures = all_listener_pressures_array[:, listener_idx]
            max_pressure = np.max(np.abs(listener_pressures))
            assert max_pressure > 1e-6, \
                f"Listener {listener_idx} should receive pressure waves, max={max_pressure}"

