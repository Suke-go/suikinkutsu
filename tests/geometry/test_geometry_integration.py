"""
Phase 2: 幾何学処理モジュールの統合テスト

Pythonバインディング経由でのテスト
"""

import pytest
import numpy as np

# geometry_moduleをインポート（ビルド後に利用可能）
try:
    import geometry_module
except ImportError:
    pytest.skip("geometry_module not built. Run 'cmake --build build' first.", allow_module_level=True)


class TestSDFGeneration:
    """SDF生成のテスト"""
    
    def test_sphere_sdf_analytical(self):
        """球面SDFの解析解との比較"""
        center = np.array([0.0, 0.0, 0.0])
        radius = 1.0
        grid_size = np.array([50, 50, 50], dtype=np.int32)
        grid_spacing = np.array([0.1, 0.1, 0.1])
        grid_origin = np.array([-2.5, -2.5, -2.5])
        
        # SDF生成
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 検証: 中心点でのSDF値は-radiusであるべき
        center_idx = (25, 25, 25)  # グリッド中心
        sdf_center = sdf_grid[center_idx]
        assert abs(sdf_center + radius) < 0.01, f"Center SDF should be -{radius}, got {sdf_center}"
        
        # 検証: 球の外側の点でのSDF値は正であるべき
        outer_idx = (0, 0, 0)  # グリッドの角
        sdf_outer = sdf_grid[outer_idx]
        assert sdf_outer > 0, f"Outer SDF should be positive, got {sdf_outer}"
        
        # 検証: 球の表面付近でのSDF値は0に近い
        # 表面は半径1.0の位置にある
        # グリッド原点(-2.5)から、半径1.0の位置はインデックス15付近
        surface_idx = (15, 25, 25)
        sdf_surface = sdf_grid[surface_idx]
        assert abs(sdf_surface) < 0.2, f"Surface SDF should be near 0, got {sdf_surface}"
    
    def test_sphere_sdf_shape(self):
        """SDFグリッドの形状確認"""
        center = np.array([0.0, 0.0, 0.0])
        radius = 1.0
        grid_size = np.array([20, 30, 40], dtype=np.int32)
        grid_spacing = np.array([0.1, 0.1, 0.1])
        grid_origin = np.array([0.0, 0.0, 0.0])
        
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 形状確認: (nz, ny, nx)
        assert sdf_grid.shape == (40, 30, 20), f"Expected shape (40, 30, 20), got {sdf_grid.shape}"


class TestIBMBoundary:
    """IBM境界ノード分類のテスト"""
    
    def test_boundary_classification_sphere(self):
        """球面での境界分類テスト"""
        center = np.array([0.0, 0.0, 0.0])
        radius = 1.0
        grid_size = np.array([50, 50, 50], dtype=np.int32)
        grid_spacing = np.array([0.1, 0.1, 0.1])
        grid_origin = np.array([-2.5, -2.5, -2.5])
        
        # SDF生成
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 境界分類
        boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
            sdf_grid, grid_size, grid_spacing
        )
        
        # 検証: 境界マスクの形状
        assert boundary_mask.shape == sdf_grid.shape, \
            f"Boundary mask shape {boundary_mask.shape} != SDF shape {sdf_grid.shape}"
        
        # 検証: 法線ベクトルの形状
        assert normal_vectors.shape == (*sdf_grid.shape, 3), \
            f"Normal vectors shape {normal_vectors.shape} != expected {(*sdf_grid.shape, 3)}"
        
        # 検証: 境界セルが存在する
        num_boundary = np.sum(boundary_mask)
        assert num_boundary > 0, "No boundary cells found"
        
        # 検証: 境界セルでの法線ベクトルが正規化されている
        boundary_indices = np.where(boundary_mask)
        for k, j, i in zip(boundary_indices[0], boundary_indices[1], boundary_indices[2]):
            normal = normal_vectors[k, j, i, :]
            norm = np.linalg.norm(normal)
            assert abs(norm - 1.0) < 0.01, \
                f"Normal vector at ({i}, {j}, {k}) is not normalized: norm={norm}"
    
    def test_normal_vectors_sphere(self):
        """球面での法線ベクトルの方向テスト"""
        center = np.array([0.0, 0.0, 0.0])
        radius = 1.0
        grid_size = np.array([50, 50, 50], dtype=np.int32)
        grid_spacing = np.array([0.1, 0.1, 0.1])
        grid_origin = np.array([-2.5, -2.5, -2.5])
        
        # SDF生成
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 法線ベクトル計算
        normal_vectors = geometry_module.compute_normal_vectors(
            sdf_grid, grid_size, grid_spacing
        )
        
        # 検証: 球の表面付近の点での法線ベクトルが半径方向を向いているか
        # グリッド中心(25, 25, 25)は原点(0, 0, 0)に近すぎるため、表面付近の点を使用
        # 表面は半径1.0の位置にある。グリッド原点(-2.5)から、半径1.0の位置はインデックス15付近
        surface_idx = (25, 25, 15)  # X方向に表面に近い点
        normal_surface = normal_vectors[surface_idx]
        
        # 原点からの方向ベクトルと比較
        grid_pos = grid_origin + np.array([15, 25, 25]) * grid_spacing
        grid_pos_norm = np.linalg.norm(grid_pos)
        if grid_pos_norm > 1e-6:  # ゼロ除算を避ける
            expected_direction = grid_pos / grid_pos_norm
            
            # 法線ベクトルは内部から外部への方向なので、符号が一致するはず
            dot_product = np.dot(normal_surface, expected_direction)
            assert dot_product > 0.5, \
                f"Normal vector should point outward, dot product={dot_product}"
        
        # 検証: 法線ベクトルが正規化されている
        norm = np.linalg.norm(normal_surface)
        assert abs(norm - 1.0) < 0.01, \
            f"Normal vector should be normalized, norm={norm}"


class TestIntegration:
    """統合テスト: SDF生成 → 境界分類の一連の流れ"""
    
    def test_end_to_end(self):
        """エンドツーエンドテスト"""
        # 1. 球面SDF生成
        center = np.array([0.0, 0.0, 0.0])
        radius = 1.0
        grid_size = np.array([30, 30, 30], dtype=np.int32)
        grid_spacing = np.array([0.1, 0.1, 0.1])
        grid_origin = np.array([-1.5, -1.5, -1.5])
        
        sdf_grid = geometry_module.generate_sphere_sdf(
            center, radius, grid_size, grid_spacing, grid_origin
        )
        
        # 2. 境界分類
        boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
            sdf_grid, grid_size, grid_spacing
        )
        
        # 3. 検証: 境界セルでのSDF値は0に近い
        boundary_indices = np.where(boundary_mask)
        for k, j, i in zip(boundary_indices[0][:10], boundary_indices[1][:10], boundary_indices[2][:10]):
            sdf_value = sdf_grid[k, j, i]
            # 境界でのSDF値は0に近い（許容誤差: 0.2）
            assert abs(sdf_value) < 0.2, \
                f"SDF value at boundary cell ({i}, {j}, {k}) should be near 0, got {sdf_value}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

