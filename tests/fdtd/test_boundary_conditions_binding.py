"""
Pythonバインディングの境界条件メソッドのテスト

set_boundary_conditions()とapply_boundary_conditions()の動作確認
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

# Phase 3のモジュール（オプション）
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False
    pytestmark = pytest.mark.skip(reason="fdtd_module not available (CUDA runtime or build required)")

# Phase 3.1のモジュール
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter


@pytest.mark.skipif(not FDTD_AVAILABLE, reason="fdtd_module not available")
class TestBoundaryConditionsBinding:
    """境界条件メソッドのバインディングテスト"""
    
    def test_set_boundary_conditions_basic(self):
        """基本的な境界条件の設定"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界マスクの作成（簡単な例：すべてFalse）
        boundary_mask = np.zeros((nz, ny, nx), dtype=bool)
        
        # 境界条件の設定（最小限のパラメータ）
        # use_dif=False, use_ibm=Falseの場合でも、normal_vectorsとsdf_gridはオプション
        # ただし、Pythonバインディング側でチェックがあるため、ダミーデータを用意
        # 実際には、normal_vectorsとsdf_gridを渡さない場合はpy::none()を渡す
        # ここでは、テストの簡略化のため、ダミーデータを渡す
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask,
            use_dif=False,
            use_ibm=False
        )
        
        # エラーが発生しないことを確認
        assert True
    
    def test_set_boundary_conditions_with_ibm(self):
        """IBMを含む境界条件の設定"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界マスク（球面の境界を模擬）
        boundary_mask = np.zeros((nz, ny, nx), dtype=bool)
        center = np.array([nx // 2, ny // 2, nz // 2])
        radius = 10
        
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    pos = np.array([i, j, k])
                    dist = np.linalg.norm(pos - center)
                    if abs(dist - radius) < 1.0:
                        boundary_mask[k, j, i] = True
        
        # 法線ベクトル（簡易版：外側方向）
        normal_vectors = np.zeros((nz, ny, nx, 3), dtype=np.float32)
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    if boundary_mask[k, j, i]:
                        pos = np.array([i, j, k], dtype=float)
                        center_pos = np.array([nx // 2, ny // 2, nz // 2], dtype=float)
                        normal = pos - center_pos
                        normal_norm = np.linalg.norm(normal)
                        if normal_norm > 0:
                            normal = normal / normal_norm
                        normal_vectors[k, j, i, :] = normal
        
        # SDFグリッド（簡易版：中心からの距離）
        sdf_grid = np.zeros((nz, ny, nx), dtype=np.float32)
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    pos = np.array([i, j, k], dtype=float)
                    center_pos = np.array([nx // 2, ny // 2, nz // 2], dtype=float)
                    dist = np.linalg.norm(pos - center_pos)
                    sdf_grid[k, j, i] = dist - radius
        
        # 境界条件の設定
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask,
            normal_vectors=normal_vectors,
            sdf_grid=sdf_grid,
            use_dif=False,
            use_ibm=True
        )
        
        # エラーが発生しないことを確認
        assert True
    
    def test_set_boundary_conditions_with_dif(self):
        """DIFを含む境界条件の設定"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界マスク
        boundary_mask = np.zeros((nz, ny, nx), dtype=bool)
        boundary_mask[0, :, :] = True  # 底面を境界に
        
        # 法線ベクトル（上向き）
        normal_vectors = np.zeros((nz, ny, nx, 3), dtype=np.float32)
        normal_vectors[0, :, :, 2] = 1.0  # z方向
        
        # IIRフィルタ係数
        params = get_default_ceramic_params()
        filter_b, filter_a, info = design_impedance_filter(
            params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=50,
            optimization_method='L-BFGS-B'
        )
        
        assert info['is_stable'], "Filter should be stable"
        
        filter_b_array = np.array(filter_b, dtype=np.float32)
        filter_a_array = np.array(filter_a, dtype=np.float32)
        
        # 境界条件の設定
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask,
            normal_vectors=normal_vectors,
            filter_b=filter_b_array,
            filter_a=filter_a_array,
            filter_order=2,
            use_dif=True,
            use_ibm=False
        )
        
        # エラーが発生しないことを確認
        assert True
    
    def test_set_boundary_conditions_with_both(self):
        """DIF + IBMの両方を含む境界条件の設定"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界マスク
        boundary_mask = np.zeros((nz, ny, nx), dtype=bool)
        center = np.array([nx // 2, ny // 2, nz // 2])
        radius = 10
        
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    pos = np.array([i, j, k])
                    dist = np.linalg.norm(pos - center)
                    if abs(dist - radius) < 1.0:
                        boundary_mask[k, j, i] = True
        
        # 法線ベクトル
        normal_vectors = np.zeros((nz, ny, nx, 3), dtype=np.float32)
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    if boundary_mask[k, j, i]:
                        pos = np.array([i, j, k], dtype=float)
                        center_pos = np.array([nx // 2, ny // 2, nz // 2], dtype=float)
                        normal = pos - center_pos
                        normal_norm = np.linalg.norm(normal)
                        if normal_norm > 0:
                            normal = normal / normal_norm
                        normal_vectors[k, j, i, :] = normal
        
        # SDFグリッド
        sdf_grid = np.zeros((nz, ny, nx), dtype=np.float32)
        for k in range(nz):
            for j in range(ny):
                for i in range(nx):
                    pos = np.array([i, j, k], dtype=float)
                    center_pos = np.array([nx // 2, ny // 2, nz // 2], dtype=float)
                    dist = np.linalg.norm(pos - center_pos)
                    sdf_grid[k, j, i] = dist - radius
        
        # IIRフィルタ係数
        params = get_default_ceramic_params()
        filter_b, filter_a, info = design_impedance_filter(
            params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=50,
            optimization_method='L-BFGS-B'
        )
        
        filter_b_array = np.array(filter_b, dtype=np.float32)
        filter_a_array = np.array(filter_a, dtype=np.float32)
        
        # 境界条件の設定（DIF + IBM）
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask,
            normal_vectors=normal_vectors,
            sdf_grid=sdf_grid,
            filter_b=filter_b_array,
            filter_a=filter_a_array,
            filter_order=2,
            use_dif=True,
            use_ibm=True
        )
        
        # エラーが発生しないことを確認
        assert True
    
    def test_apply_boundary_conditions(self):
        """apply_boundary_conditions()の動作確認"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 境界条件の設定
        boundary_mask = np.zeros((nz, ny, nx), dtype=bool)
        boundary_mask[0, :, :] = True
        
        # ダミーのnormal_vectorsを用意
        normal_vectors = np.zeros((nz, ny, nx, 3), dtype=np.float32)
        
        solver.set_boundary_conditions(
            boundary_mask=boundary_mask,
            normal_vectors=normal_vectors,
            use_dif=False,
            use_ibm=False
        )
        
        # ソースの注入
        solver.inject_source_gaussian(nx // 2, ny // 2, nz // 2, 1.0, sigma=2.0)
        
        # update()の後にapply_boundary_conditions()を呼び出し
        solver.update()
        solver.apply_boundary_conditions()
        
        # エラーが発生しないことを確認
        pressure = solver.get_pressure()
        assert pressure.shape == (nz, ny, nx)
    
    def test_boundary_conditions_shape_validation(self):
        """境界条件の形状検証"""
        nx, ny, nz = 32, 32, 32
        dx = dy = dz = 0.01
        dt = 1e-5
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 間違った形状の境界マスク
        wrong_mask = np.zeros((nz, ny, nx + 1), dtype=bool)  # サイズ不一致
        
        with pytest.raises(RuntimeError):
            solver.set_boundary_conditions(
                boundary_mask=wrong_mask,
                use_dif=False,
                use_ibm=False
            )
        
        # 正しい形状の境界マスク
        correct_mask = np.zeros((nz, ny, nx), dtype=bool)
        normal_vectors = np.zeros((nz, ny, nx, 3), dtype=np.float32)
        solver.set_boundary_conditions(
            boundary_mask=correct_mask,
            normal_vectors=normal_vectors,
            use_dif=False,
            use_ibm=False
        )
        
        # エラーが発生しないことを確認
        assert True


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

