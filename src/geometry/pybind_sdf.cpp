#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <pybind11/stl.h>
#include "sdf_generation.h"

namespace py = pybind11;

/**
 * @brief Pythonバインディング: SDF生成
 */
py::array_t<double> generate_sdf_py(
    py::array_t<double> profile_points,  // shape: (N, 2)
    py::array_t<int> grid_size,          // shape: (3,)
    py::array_t<double> grid_spacing,    // shape: (3,)
    py::array_t<double> grid_origin      // shape: (3,)
) {
    // 入力の検証
    if (profile_points.ndim() != 2 || profile_points.shape(1) != 2) {
        throw std::runtime_error("profile_points must be shape (N, 2)");
    }
    if (grid_size.ndim() != 1 || grid_size.shape(0) != 3) {
        throw std::runtime_error("grid_size must be shape (3,)");
    }
    if (grid_spacing.ndim() != 1 || grid_spacing.shape(0) != 3) {
        throw std::runtime_error("grid_spacing must be shape (3,)");
    }
    if (grid_origin.ndim() != 1 || grid_origin.shape(0) != 3) {
        throw std::runtime_error("grid_origin must be shape (3,)");
    }
    
    // NumPy配列からC++の型に変換
    auto profile_buf = profile_points.unchecked<2>();
    int num_points = profile_points.shape(0);
    std::vector<Eigen::Vector2d> profile_vec;
    profile_vec.reserve(num_points);
    for (int i = 0; i < num_points; ++i) {
        profile_vec.emplace_back(profile_buf(i, 0), profile_buf(i, 1));
    }
    
    auto grid_size_buf = grid_size.unchecked<1>();
    Eigen::Vector3i grid_size_vec(
        grid_size_buf(0),
        grid_size_buf(1),
        grid_size_buf(2)
    );
    
    auto grid_spacing_buf = grid_spacing.unchecked<1>();
    Eigen::Vector3d grid_spacing_vec(
        grid_spacing_buf(0),
        grid_spacing_buf(1),
        grid_spacing_buf(2)
    );
    
    auto grid_origin_buf = grid_origin.unchecked<1>();
    Eigen::Vector3d grid_origin_vec(
        grid_origin_buf(0),
        grid_origin_buf(1),
        grid_origin_buf(2)
    );
    
    // SDF計算
    std::vector<double> sdf_grid;
    generate_sdf(
        profile_vec,
        grid_size_vec,
        grid_spacing_vec,
        grid_origin_vec,
        sdf_grid
    );
    
    // 出力配列のサイズ
    int nx = grid_size_vec.x();
    int ny = grid_size_vec.y();
    int nz = grid_size_vec.z();
    int total_size = nx * ny * nz;
    
    // NumPy配列として返す
    auto result = py::array_t<double>({nz, ny, nx});
    auto result_buf = result.mutable_unchecked<3>();
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int linear_idx = k * (nx * ny) + j * nx + i;
                result_buf(k, j, i) = sdf_grid[linear_idx];
            }
        }
    }
    
    return result;
}

/**
 * @brief Pythonバインディング: 球面SDF生成（テスト用）
 */
py::array_t<double> generate_sphere_sdf_py(
    py::array_t<double> center,          // shape: (3,)
    double radius,
    py::array_t<int> grid_size,         // shape: (3,)
    py::array_t<double> grid_spacing,   // shape: (3,)
    py::array_t<double> grid_origin     // shape: (3,)
) {
    // 入力の検証
    if (center.ndim() != 1 || center.shape(0) != 3) {
        throw std::runtime_error("center must be shape (3,)");
    }
    if (grid_size.ndim() != 1 || grid_size.shape(0) != 3) {
        throw std::runtime_error("grid_size must be shape (3,)");
    }
    if (grid_spacing.ndim() != 1 || grid_spacing.shape(0) != 3) {
        throw std::runtime_error("grid_spacing must be shape (3,)");
    }
    if (grid_origin.ndim() != 1 || grid_origin.shape(0) != 3) {
        throw std::runtime_error("grid_origin must be shape (3,)");
    }
    
    // NumPy配列からC++の型に変換
    auto center_buf = center.unchecked<1>();
    Eigen::Vector3d center_vec(
        center_buf(0),
        center_buf(1),
        center_buf(2)
    );
    
    auto grid_size_buf = grid_size.unchecked<1>();
    Eigen::Vector3i grid_size_vec(
        grid_size_buf(0),
        grid_size_buf(1),
        grid_size_buf(2)
    );
    
    auto grid_spacing_buf = grid_spacing.unchecked<1>();
    Eigen::Vector3d grid_spacing_vec(
        grid_spacing_buf(0),
        grid_spacing_buf(1),
        grid_spacing_buf(2)
    );
    
    auto grid_origin_buf = grid_origin.unchecked<1>();
    Eigen::Vector3d grid_origin_vec(
        grid_origin_buf(0),
        grid_origin_buf(1),
        grid_origin_buf(2)
    );
    
    // SDF計算
    std::vector<double> sdf_grid;
    generate_sphere_sdf(
        center_vec,
        radius,
        grid_size_vec,
        grid_spacing_vec,
        grid_origin_vec,
        sdf_grid
    );
    
    // 出力配列のサイズ
    int nx = grid_size_vec.x();
    int ny = grid_size_vec.y();
    int nz = grid_size_vec.z();
    
    // NumPy配列として返す
    auto result = py::array_t<double>({nz, ny, nx});
    auto result_buf = result.mutable_unchecked<3>();
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int linear_idx = k * (nx * ny) + j * nx + i;
                result_buf(k, j, i) = sdf_grid[linear_idx];
            }
        }
    }
    
    return result;
}

