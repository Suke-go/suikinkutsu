#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <pybind11/stl.h>
#include "ibm_boundary.h"

namespace py = pybind11;

// pybind_sdf.cppで定義される関数の前方宣言
py::array_t<double> generate_sdf_py(
    py::array_t<double> profile_points,
    py::array_t<int> grid_size,
    py::array_t<double> grid_spacing,
    py::array_t<double> grid_origin
);

py::array_t<double> generate_sphere_sdf_py(
    py::array_t<double> center,
    double radius,
    py::array_t<int> grid_size,
    py::array_t<double> grid_spacing,
    py::array_t<double> grid_origin
);

/**
 * @brief Pythonバインディング: IBM境界ノード分類
 */
std::tuple<py::array_t<bool>, py::array_t<double>> classify_boundary_nodes_py(
    py::array_t<double> sdf_grid,       // shape: (nz, ny, nx)
    py::array_t<int> grid_size,        // shape: (3,)
    py::array_t<double> grid_spacing   // shape: (3,)
) {
    // 入力の検証
    if (sdf_grid.ndim() != 3) {
        throw std::runtime_error("sdf_grid must be 3D array (nz, ny, nx)");
    }
    if (grid_size.ndim() != 1 || grid_size.shape(0) != 3) {
        throw std::runtime_error("grid_size must be shape (3,)");
    }
    if (grid_spacing.ndim() != 1 || grid_spacing.shape(0) != 3) {
        throw std::runtime_error("grid_spacing must be shape (3,)");
    }
    
    // NumPy配列からC++の型に変換
    auto sdf_buf = sdf_grid.unchecked<3>();
    int nz = sdf_grid.shape(0);
    int ny = sdf_grid.shape(1);
    int nx = sdf_grid.shape(2);
    
    // グリッドサイズの検証
    auto grid_size_buf = grid_size.unchecked<1>();
    if (grid_size_buf(0) != nx || grid_size_buf(1) != ny || grid_size_buf(2) != nz) {
        throw std::runtime_error("grid_size does not match sdf_grid dimensions");
    }
    
    Eigen::Vector3i grid_size_vec(nx, ny, nz);
    
    auto grid_spacing_buf = grid_spacing.unchecked<1>();
    Eigen::Vector3d grid_spacing_vec(
        grid_spacing_buf(0),
        grid_spacing_buf(1),
        grid_spacing_buf(2)
    );
    
    // SDFグリッドを1次元配列に変換
    std::vector<double> sdf_vec;
    sdf_vec.reserve(nx * ny * nz);
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                sdf_vec.push_back(sdf_buf(k, j, i));
            }
        }
    }
    
    // 境界ノード分類
    std::vector<bool> boundary_mask;
    std::vector<Eigen::Vector3d> normal_vectors;
    classify_boundary_nodes(
        sdf_vec,
        grid_size_vec,
        grid_spacing_vec,
        boundary_mask,
        normal_vectors
    );
    
    // 境界マスクをNumPy配列として返す
    auto boundary_mask_array = py::array_t<bool>({nz, ny, nx});
    auto boundary_mask_buf = boundary_mask_array.mutable_unchecked<3>();
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int linear_idx = k * (nx * ny) + j * nx + i;
                boundary_mask_buf(k, j, i) = boundary_mask[linear_idx];
            }
        }
    }
    
    // 法線ベクトルをNumPy配列として返す (shape: (nz, ny, nx, 3))
    auto normal_vectors_array = py::array_t<double>({nz, ny, nx, 3});
    auto normal_vectors_buf = normal_vectors_array.mutable_unchecked<4>();
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int linear_idx = k * (nx * ny) + j * nx + i;
                const Eigen::Vector3d& normal = normal_vectors[linear_idx];
                normal_vectors_buf(k, j, i, 0) = normal.x();
                normal_vectors_buf(k, j, i, 1) = normal.y();
                normal_vectors_buf(k, j, i, 2) = normal.z();
            }
        }
    }
    
    return std::make_tuple(boundary_mask_array, normal_vectors_array);
}

/**
 * @brief Pythonバインディング: 法線ベクトル計算のみ
 */
py::array_t<double> compute_normal_vectors_py(
    py::array_t<double> sdf_grid,       // shape: (nz, ny, nx)
    py::array_t<int> grid_size,        // shape: (3,)
    py::array_t<double> grid_spacing   // shape: (3,)
) {
    // 入力の検証
    if (sdf_grid.ndim() != 3) {
        throw std::runtime_error("sdf_grid must be 3D array (nz, ny, nx)");
    }
    if (grid_size.ndim() != 1 || grid_size.shape(0) != 3) {
        throw std::runtime_error("grid_size must be shape (3,)");
    }
    if (grid_spacing.ndim() != 1 || grid_spacing.shape(0) != 3) {
        throw std::runtime_error("grid_spacing must be shape (3,)");
    }
    
    // NumPy配列からC++の型に変換
    auto sdf_buf = sdf_grid.unchecked<3>();
    int nz = sdf_grid.shape(0);
    int ny = sdf_grid.shape(1);
    int nx = sdf_grid.shape(2);
    
    auto grid_size_buf = grid_size.unchecked<1>();
    Eigen::Vector3i grid_size_vec(nx, ny, nz);
    
    auto grid_spacing_buf = grid_spacing.unchecked<1>();
    Eigen::Vector3d grid_spacing_vec(
        grid_spacing_buf(0),
        grid_spacing_buf(1),
        grid_spacing_buf(2)
    );
    
    // SDFグリッドを1次元配列に変換
    std::vector<double> sdf_vec;
    sdf_vec.reserve(nx * ny * nz);
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                sdf_vec.push_back(sdf_buf(k, j, i));
            }
        }
    }
    
    // 法線ベクトル計算
    std::vector<Eigen::Vector3d> normal_vectors;
    compute_normal_vectors(
        sdf_vec,
        grid_size_vec,
        grid_spacing_vec,
        normal_vectors
    );
    
    // 法線ベクトルをNumPy配列として返す (shape: (nz, ny, nx, 3))
    auto normal_vectors_array = py::array_t<double>({nz, ny, nx, 3});
    auto normal_vectors_buf = normal_vectors_array.mutable_unchecked<4>();
    
    for (int k = 0; k < nz; ++k) {
        for (int j = 0; j < ny; ++j) {
            for (int i = 0; i < nx; ++i) {
                int linear_idx = k * (nx * ny) + j * nx + i;
                const Eigen::Vector3d& normal = normal_vectors[linear_idx];
                normal_vectors_buf(k, j, i, 0) = normal.x();
                normal_vectors_buf(k, j, i, 1) = normal.y();
                normal_vectors_buf(k, j, i, 2) = normal.z();
            }
        }
    }
    
    return normal_vectors_array;
}

// Python module definition
PYBIND11_MODULE(geometry_module, m) {
    m.doc() = "Phase 2: Geometry processing module (SDF generation and IBM boundary classification)";
    
    // SDF generation functions
    m.def("generate_sdf", &generate_sdf_py,
          "Generate SDF from bottle profile (rotation body)",
          py::arg("profile_points"),
          py::arg("grid_size"),
          py::arg("grid_spacing"),
          py::arg("grid_origin"));
    
    m.def("generate_sphere_sdf", &generate_sphere_sdf_py,
          "Generate sphere SDF (for testing)",
          py::arg("center"),
          py::arg("radius"),
          py::arg("grid_size"),
          py::arg("grid_spacing"),
          py::arg("grid_origin"));
    
    // IBM boundary classification functions
    m.def("classify_boundary_nodes", &classify_boundary_nodes_py,
          "Classify boundary nodes from SDF grid and compute normal vectors",
          py::arg("sdf_grid"),
          py::arg("grid_size"),
          py::arg("grid_spacing"));
    
    m.def("compute_normal_vectors", &compute_normal_vectors_py,
          "Compute normal vectors from SDF grid",
          py::arg("sdf_grid"),
          py::arg("grid_size"),
          py::arg("grid_spacing"));
}

