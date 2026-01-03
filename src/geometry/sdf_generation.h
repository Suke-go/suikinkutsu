#ifndef SDF_GENERATION_H
#define SDF_GENERATION_H

#include <vector>
#include <Eigen/Dense>

/**
 * @brief 符号付き距離場（SDF）生成モジュール
 * 
 * 瓶の断面プロファイルから回転体を生成し、3Dグリッド上でSDFを計算します。
 */

/**
 * @brief 回転体を生成してSDFを計算
 * 
 * @param profile_points 瓶の断面プロファイル点（2D、Z軸周りに回転）
 * @param grid_size グリッドサイズ [nx, ny, nz]
 * @param grid_spacing グリッド間隔 [dx, dy, dz] [m]
 * @param grid_origin グリッド原点 [x0, y0, z0] [m]
 * @param sdf_grid 出力: SDFグリッド (nx * ny * nz の1次元配列として出力)
 * 
 * @note 内部: φ < 0, 外部: φ > 0, 壁面上: φ = 0
 */
void generate_sdf(
    const std::vector<Eigen::Vector2d>& profile_points,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    const Eigen::Vector3d& grid_origin,
    std::vector<double>& sdf_grid
);

/**
 * @brief 球面のSDFを生成（テスト用）
 * 
 * @param center 球の中心 [x, y, z] [m]
 * @param radius 球の半径 [m]
 * @param grid_size グリッドサイズ [nx, ny, nz]
 * @param grid_spacing グリッド間隔 [dx, dy, dz] [m]
 * @param grid_origin グリッド原点 [x0, y0, z0] [m]
 * @param sdf_grid 出力: SDFグリッド
 */
void generate_sphere_sdf(
    const Eigen::Vector3d& center,
    double radius,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    const Eigen::Vector3d& grid_origin,
    std::vector<double>& sdf_grid
);

#endif // SDF_GENERATION_H

