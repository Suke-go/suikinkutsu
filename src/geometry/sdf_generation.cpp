#include "sdf_generation.h"
#include <cmath>
#include <algorithm>
#include <limits>

// libiglを使用する場合のインクルード
// #include <igl/signed_distance.h>
// 現時点では、libiglなしで基本的な実装を提供

/**
 * @brief 点から線分への最短距離を計算
 */
double point_to_segment_distance(
    const Eigen::Vector2d& point,
    const Eigen::Vector2d& seg_start,
    const Eigen::Vector2d& seg_end
) {
    Eigen::Vector2d seg = seg_end - seg_start;
    double seg_len_sq = seg.squaredNorm();
    
    if (seg_len_sq < 1e-10) {
        // 線分が点の場合
        return (point - seg_start).norm();
    }
    
    double t = std::max(0.0, std::min(1.0, (point - seg_start).dot(seg) / seg_len_sq));
    Eigen::Vector2d proj = seg_start + t * seg;
    return (point - proj).norm();
}

/**
 * @brief 2D点が閉じた輪郭の内部にあるか判定（Ray casting algorithm）
 */
bool is_point_inside_contour(
    const Eigen::Vector2d& point,
    const std::vector<Eigen::Vector2d>& contour
) {
    if (contour.size() < 3) {
        return false;
    }
    
    int intersections = 0;
    for (size_t i = 0; i < contour.size(); ++i) {
        size_t j = (i + 1) % contour.size();
        const Eigen::Vector2d& p1 = contour[i];
        const Eigen::Vector2d& p2 = contour[j];
        
        // 水平線（y = point.y）との交点をチェック
        if ((p1.y() > point.y()) != (p2.y() > point.y())) {
            double x_intersect = (point.y() - p1.y()) * (p2.x() - p1.x()) / (p2.y() - p1.y()) + p1.x();
            if (x_intersect > point.x()) {
                intersections++;
            }
        }
    }
    return (intersections % 2) == 1;
}

/**
 * @brief 回転体のSDFを計算（簡易実装）
 * 
 * プロファイル点から回転体を生成し、各グリッド点での符号付き距離を計算します。
 * この実装は、libiglを使用する前の基本的な実装です。
 */
void generate_sdf(
    const std::vector<Eigen::Vector2d>& profile_points,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    const Eigen::Vector3d& grid_origin,
    std::vector<double>& sdf_grid
) {
    if (profile_points.empty()) {
        sdf_grid.clear();
        return;
    }
    
    int nx = grid_size.x();
    int ny = grid_size.y();
    int nz = grid_size.z();
    int total_size = nx * ny * nz;
    
    sdf_grid.resize(total_size);
    
    // 各グリッド点についてSDFを計算
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                // グリッド点の座標
                Eigen::Vector3d grid_pos(
                    grid_origin.x() + i * grid_spacing.x(),
                    grid_origin.y() + j * grid_spacing.y(),
                    grid_origin.z() + k * grid_spacing.z()
                );
                
                // 2D投影（XZ平面、Y軸周りに回転）
                double r = std::sqrt(grid_pos.x() * grid_pos.x() + grid_pos.z() * grid_pos.z());
                Eigen::Vector2d proj_point(r, grid_pos.y());
                
                // プロファイル輪郭への最短距離を計算
                double min_dist = std::numeric_limits<double>::max();
                for (size_t idx = 0; idx < profile_points.size(); ++idx) {
                    size_t next_idx = (idx + 1) % profile_points.size();
                    double dist = point_to_segment_distance(
                        proj_point,
                        profile_points[idx],
                        profile_points[next_idx]
                    );
                    min_dist = std::min(min_dist, dist);
                }
                
                // 内部/外部の判定
                bool inside = is_point_inside_contour(proj_point, profile_points);
                
                // SDF値: 内部は負、外部は正
                double sdf_value = inside ? -min_dist : min_dist;
                
                int linear_idx = k * (nx * ny) + j * nx + i;
                sdf_grid[linear_idx] = sdf_value;
            }
        }
    }
}

/**
 * @brief 球面のSDFを生成（テスト用、解析解）
 */
void generate_sphere_sdf(
    const Eigen::Vector3d& center,
    double radius,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    const Eigen::Vector3d& grid_origin,
    std::vector<double>& sdf_grid
) {
    int nx = grid_size.x();
    int ny = grid_size.y();
    int nz = grid_size.z();
    int total_size = nx * ny * nz;
    
    sdf_grid.resize(total_size);
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                Eigen::Vector3d grid_pos(
                    grid_origin.x() + i * grid_spacing.x(),
                    grid_origin.y() + j * grid_spacing.y(),
                    grid_origin.z() + k * grid_spacing.z()
                );
                
                // 中心からの距離
                double dist = (grid_pos - center).norm();
                
                // SDF値: 内部は負、外部は正
                double sdf_value = dist - radius;
                
                int linear_idx = k * (nx * ny) + j * nx + i;
                sdf_grid[linear_idx] = sdf_value;
            }
        }
    }
}

