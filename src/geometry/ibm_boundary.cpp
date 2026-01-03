#include "ibm_boundary.h"
#include <cmath>
#include <algorithm>

/**
 * @brief 線形インデックスを計算
 */
inline int linear_index(int i, int j, int k, int nx, int ny) {
    return k * (nx * ny) + j * nx + i;
}

/**
 * @brief グリッド境界内かチェック
 */
inline bool is_valid_index(int i, int j, int k, int nx, int ny, int nz) {
    return (i >= 0 && i < nx && j >= 0 && j < ny && k >= 0 && k < nz);
}

/**
 * @brief 中心差分で勾配を計算
 */
Eigen::Vector3d compute_gradient(
    const std::vector<double>& sdf_grid,
    int i, int j, int k,
    int nx, int ny, int nz,
    const Eigen::Vector3d& grid_spacing
) {
    double dx = grid_spacing.x();
    double dy = grid_spacing.y();
    double dz = grid_spacing.z();
    
    // 中心差分
    double df_dx = 0.0;
    double df_dy = 0.0;
    double df_dz = 0.0;
    
    // X方向の勾配
    if (i > 0 && i < nx - 1) {
        int idx_left = linear_index(i - 1, j, k, nx, ny);
        int idx_right = linear_index(i + 1, j, k, nx, ny);
        df_dx = (sdf_grid[idx_right] - sdf_grid[idx_left]) / (2.0 * dx);
    } else if (i == 0) {
        // 前進差分
        int idx_right = linear_index(i + 1, j, k, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dx = (sdf_grid[idx_right] - sdf_grid[idx_center]) / dx;
    } else {
        // 後退差分
        int idx_left = linear_index(i - 1, j, k, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dx = (sdf_grid[idx_center] - sdf_grid[idx_left]) / dx;
    }
    
    // Y方向の勾配
    if (j > 0 && j < ny - 1) {
        int idx_down = linear_index(i, j - 1, k, nx, ny);
        int idx_up = linear_index(i, j + 1, k, nx, ny);
        df_dy = (sdf_grid[idx_up] - sdf_grid[idx_down]) / (2.0 * dy);
    } else if (j == 0) {
        int idx_up = linear_index(i, j + 1, k, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dy = (sdf_grid[idx_up] - sdf_grid[idx_center]) / dy;
    } else {
        int idx_down = linear_index(i, j - 1, k, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dy = (sdf_grid[idx_center] - sdf_grid[idx_down]) / dy;
    }
    
    // Z方向の勾配
    if (k > 0 && k < nz - 1) {
        int idx_back = linear_index(i, j, k - 1, nx, ny);
        int idx_front = linear_index(i, j, k + 1, nx, ny);
        df_dz = (sdf_grid[idx_front] - sdf_grid[idx_back]) / (2.0 * dz);
    } else if (k == 0) {
        int idx_front = linear_index(i, j, k + 1, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dz = (sdf_grid[idx_front] - sdf_grid[idx_center]) / dz;
    } else {
        int idx_back = linear_index(i, j, k - 1, nx, ny);
        int idx_center = linear_index(i, j, k, nx, ny);
        df_dz = (sdf_grid[idx_center] - sdf_grid[idx_back]) / dz;
    }
    
    return Eigen::Vector3d(df_dx, df_dy, df_dz);
}

/**
 * @brief 境界ノードを分類し、法線ベクトルを計算
 */
void classify_boundary_nodes(
    const std::vector<double>& sdf_grid,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    std::vector<bool>& boundary_mask,
    std::vector<Eigen::Vector3d>& normal_vectors
) {
    int nx = grid_size.x();
    int ny = grid_size.y();
    int nz = grid_size.z();
    int total_size = nx * ny * nz;
    
    boundary_mask.resize(total_size, false);
    normal_vectors.resize(total_size);
    
    // まず法線ベクトルを計算
    compute_normal_vectors(sdf_grid, grid_size, grid_spacing, normal_vectors);
    
    // 境界セルの検出: SDF値の符号が隣接点と異なるセル
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int idx = linear_index(i, j, k, nx, ny);
                double sdf_center = sdf_grid[idx];
                bool is_boundary = false;
                
                // 6近傍をチェック
                int neighbors[6][3] = {
                    {i - 1, j, k}, {i + 1, j, k},
                    {i, j - 1, k}, {i, j + 1, k},
                    {i, j, k - 1}, {i, j, k + 1}
                };
                
                for (int n = 0; n < 6; ++n) {
                    int ni = neighbors[n][0];
                    int nj = neighbors[n][1];
                    int nk = neighbors[n][2];
                    
                    if (is_valid_index(ni, nj, nk, nx, ny, nz)) {
                        int nidx = linear_index(ni, nj, nk, nx, ny);
                        double sdf_neighbor = sdf_grid[nidx];
                        
                        // 符号が異なる場合、境界セル
                        if ((sdf_center < 0.0) != (sdf_neighbor < 0.0)) {
                            is_boundary = true;
                            break;
                        }
                    }
                }
                
                boundary_mask[idx] = is_boundary;
            }
        }
    }
}

/**
 * @brief SDFグリッドから法線ベクトルを計算
 */
void compute_normal_vectors(
    const std::vector<double>& sdf_grid,
    const Eigen::Vector3i& grid_size,
    const Eigen::Vector3d& grid_spacing,
    std::vector<Eigen::Vector3d>& normal_vectors
) {
    int nx = grid_size.x();
    int ny = grid_size.y();
    int nz = grid_size.z();
    int total_size = nx * ny * nz;
    
    normal_vectors.resize(total_size);
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int idx = linear_index(i, j, k, nx, ny);
                
                // 勾配を計算
                Eigen::Vector3d grad = compute_gradient(
                    sdf_grid, i, j, k, nx, ny, nz, grid_spacing
                );
                
                // 正規化
                double grad_norm = grad.norm();
                if (grad_norm > 1e-10) {
                    normal_vectors[idx] = grad / grad_norm;
                } else {
                    // 勾配がゼロの場合、デフォルトの法線（上方向）
                    normal_vectors[idx] = Eigen::Vector3d(0.0, 1.0, 0.0);
                }
            }
        }
    }
}

