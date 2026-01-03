#ifndef IBM_BOUNDARY_H
#define IBM_BOUNDARY_H

#include <vector>
#include <Eigen/Dense>

/**
 * @brief IBM（Immersed Boundary Method）境界ノード分類モジュール
 * 
 * SDFグリッドから境界セルを検出し、法線ベクトルを計算します。
 */

/**
 * @brief 境界ノードを分類し、法線ベクトルを計算
 * 
 * @param sdf_grid SDFグリッド (nx * ny * nz の1次元配列)
 * @param grid_size グリッドサイズ [nx, ny, nz]
 * @param grid_spacing グリッド間隔 [dx, dy, dz] [m]
 * @param boundary_mask 出力: 境界セルのマスク (nx * ny * nz の1次元配列)
 * @param normal_vectors 出力: 法線ベクトル (nx * ny * nz * 3 の1次元配列、[nx, ny, nz, ...])
 * 
 * @note 境界セル: SDF値の符号が隣接点と異なるセル
 * @note 法線ベクトル: n⃗ = ∇φ / |∇φ| (内部から外部への方向を正とする)
 */
void classify_boundary_nodes(
    const std::vector<double>& sdf_grid,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    std::vector<bool>& boundary_mask,
    std::vector<Eigen::Vector3d>& normal_vectors
);

/**
 * @brief SDFグリッドから法線ベクトルを計算（境界セル以外でも計算可能）
 * 
 * @param sdf_grid SDFグリッド
 * @param grid_size グリッドサイズ
 * @param grid_spacing グリッド間隔
 * @param normal_vectors 出力: 法線ベクトル
 */
void compute_normal_vectors(
    const std::vector<double>& sdf_grid,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    std::vector<Eigen::Vector3d>& normal_vectors
);

#endif // IBM_BOUNDARY_H

