"""
Phase 2 + Phase 3統合テスト

Phase 2の境界条件（SDF、境界マスク、法線ベクトル）をPhase 3のFDTDソルバーに適用するテスト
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
    reason="geometry_module or fdtd_module not available (CUDA runtime or build required)"
)


@pytest.mark.skipif(not (GEOMETRY_AVAILABLE and FDTD_AVAILABLE), 
                    reason="Required modules not available")
class TestPhase2Phase3Integration:
    """Phase 2 + Phase 3統合テスト"""
    
    def test_boundary_conditions_setup(self):
        """Phase 2の境界条件をPhase 3のFDTDソルバーに設定するテスト"""
        # Phase 2: SDFと境界条件の生成
        grid_size = np.array([32, 32, 32], dtype=np.int32)
        grid_spacing = np.array([0.01, 0.01, 0.01])
        grid_origin = np.array([-0.16, -0.16, -0.16])
        
        center = np.array([0.0, 0.0, 0.0])
        radius = 0.1
        
        # SDF生成
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 境界ノード分類
        boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
            sdf_grid, grid_size, grid_spacing
        )
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
        dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界条件の設定（IBMのみ、DIFなし）
        # データ形式の変換: Phase 2は(nz, ny, nx)形式、Phase 3も同じ形式を期待
        boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
        normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
        sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
        
        # 境界条件の設定
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask_3d,
            normal_vectors=normal_vectors_4d,
            sdf_grid=sdf_grid_3d,
            use_dif=False,
            use_ibm=True
        )
        
        # ソースの注入とシミュレーション実行
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        solver.inject_source_gaussian(source_x, source_y, source_z, 1.0, sigma=2.0)
        
        # 数ステップ実行
        for _ in range(50):
            solver.update()
        
        # 圧力場の確認
        pressure = solver.get_pressure()
        assert not np.allclose(pressure, 0.0), "Pressure field should have changed"
    
    def test_boundary_conditions_with_dif(self):
        """DIF（デジタル・インピーダンス・フィルタ）を含む境界条件の設定"""
        # Phase 2: SDFと境界条件の生成
        grid_size = np.array([32, 32, 32], dtype=np.int32)
        grid_spacing = np.array([0.01, 0.01, 0.01])
        grid_origin = np.array([-0.16, -0.16, -0.16])
        
        center = np.array([0.0, 0.0, 0.0])
        radius = 0.1
        
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
            sdf_grid, grid_size, grid_spacing
        )
        
        # Phase 3.1: IIRフィルタ係数の設計
        params = get_default_ceramic_params()
        b, a, info = design_impedance_filter(
            params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=100,
            optimization_method='L-BFGS-B'
        )
        
        assert info['is_stable'], "Filter should be stable"
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
        dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界条件の設定（DIF + IBM）
        boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
        normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
        sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)
        
        filter_b = np.array(b, dtype=np.float32)
        filter_a = np.array(a, dtype=np.float32)
        
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask_3d,
            normal_vectors=normal_vectors_4d,
            sdf_grid=sdf_grid_3d,
            filter_b=filter_b,
            filter_a=filter_a,
            filter_order=2,
            use_dif=True,
            use_ibm=True
        )
        
        # ソースの注入とシミュレーション実行
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        solver.inject_source_gaussian(source_x, source_y, source_z, 1.0, sigma=2.0)
        
        # 数ステップ実行
        for _ in range(50):
            solver.update()
        
        # 圧力場の確認
        pressure = solver.get_pressure()
        assert not np.allclose(pressure, 0.0), "Pressure field should have changed"
    
    def test_boundary_reflection(self):
        """境界での反射の確認"""
        # Phase 2: 球面SDFの生成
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
        
        # Phase 3: FDTDソルバーの初期化
        nx, ny, nz = grid_size[0], grid_size[1], grid_size[2]
        dx, dy, dz = grid_spacing[0], grid_spacing[1], grid_spacing[2]
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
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
        
        # ソースを中心に注入
        source_x, source_y, source_z = nx // 2, ny // 2, nz // 2
        solver.inject_source_gaussian(source_x, source_y, source_z, 1.0, sigma=3.0)
        
        # 初期圧力場の記録
        pressure_initial = solver.get_pressure()
        
        # 数ステップ実行
        num_steps = 100
        for _ in range(num_steps):
            solver.update()
        
        # 最終圧力場
        pressure_final = solver.get_pressure()
        
        # 境界付近で圧力が変化していることを確認（反射の証拠）
        # 境界ノードの位置を取得
        boundary_indices = np.where(boundary_mask_3d)
        if len(boundary_indices[0]) > 0:
            # 境界ノードでの圧力変化を確認
            boundary_pressures = pressure_final[boundary_indices]
            assert not np.allclose(boundary_pressures, 0.0, atol=1e-6), \
                "Boundary nodes should have non-zero pressure after reflection"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

