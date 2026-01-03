#include <pybind11/pybind11.h>
#include <pybind11/numpy.h>
#include <pybind11/stl.h>
#include "fdtd_solver.h"

namespace py = pybind11;

/**
 * @brief Pythonバインディング: FDTDソルバー
 * 
 * Task 3.2: 27点IWBスキームのCUDA実装をPythonから使用可能にする
 */

// FDTDSolverクラスのPythonラッパー
class FDTDSolverPy {
public:
    FDTDSolverPy(int nx, int ny, int nz,
                 float dx, float dy, float dz,
                 float dt, float sound_speed)
        : solver_(nx, ny, nz, dx, dy, dz, dt, sound_speed)
    {
    }
    
    void update(bool apply_boundary = true) {
        solver_.update(apply_boundary);
    }
    
    void inject_source(int x, int y, int z, float value) {
        solver_.inject_source(x, y, z, value);
    }
    
    void inject_source_gaussian(int x, int y, int z, float value, float sigma = 1.0f) {
        solver_.inject_source_gaussian(x, y, z, value, sigma);
    }
    
    py::array_t<float> get_pressure() {
        int nx, ny, nz;
        solver_.get_grid_size(nx, ny, nz);
        
        // NumPy配列を作成
        auto result = py::array_t<float>({nz, ny, nx});
        auto buf = result.mutable_unchecked<3>();
        
        // C++の1次元配列にコピー
        std::vector<float> pressure(nx * ny * nz);
        solver_.get_pressure(pressure.data());
        
        // NumPy配列に変換（shape: (nz, ny, nx)）
        for (int k = 0; k < nz; ++k) {
            for (int j = 0; j < ny; ++j) {
                for (int i = 0; i < nx; ++i) {
                    int linear_idx = i + j * nx + k * nx * ny;
                    buf(k, j, i) = pressure[linear_idx];
                }
            }
        }
        
        return result;
    }
    
    void set_pressure(py::array_t<float> pressure) {
        // 入力の検証
        if (pressure.ndim() != 3) {
            throw std::runtime_error("pressure must be 3D array (nz, ny, nx)");
        }
        
        int nx, ny, nz;
        solver_.get_grid_size(nx, ny, nz);
        
        if (pressure.shape(0) != nz || pressure.shape(1) != ny || pressure.shape(2) != nx) {
            throw std::runtime_error("pressure shape does not match grid size");
        }
        
        // NumPy配列からC++の1次元配列に変換
        auto buf = pressure.unchecked<3>();
        std::vector<float> pressure_vec(nx * ny * nz);
        
        for (int k = 0; k < nz; ++k) {
            for (int j = 0; j < ny; ++j) {
                for (int i = 0; i < nx; ++i) {
                    int linear_idx = i + j * nx + k * nx * ny;
                    pressure_vec[linear_idx] = buf(k, j, i);
                }
            }
        }
        
        solver_.set_pressure(pressure_vec.data());
    }
    
    std::tuple<int, int, int> get_grid_size() const {
        int nx, ny, nz;
        solver_.get_grid_size(nx, ny, nz);
        return std::make_tuple(nx, ny, nz);
    }

    std::tuple<float, float, float> get_grid_spacing() const {
        float dx, dy, dz;
        solver_.get_grid_spacing(dx, dy, dz);
        return std::make_tuple(dx, dy, dz);
    }

    float get_time_step() const {
        return solver_.get_time_step();
    }

    float get_sound_speed() const {
        return solver_.get_sound_speed();
    }

    float get_effective_sound_speed() const {
        return solver_.get_effective_sound_speed();
    }

    void set_global_damping(float damping) {
        solver_.set_global_damping(damping);
    }

    float get_global_damping() const {
        return solver_.get_global_damping();
    }

    void set_sound_diffusivity(float diffusivity) {
        solver_.set_sound_diffusivity(diffusivity);
    }

    float get_sound_diffusivity() const {
        return solver_.get_sound_diffusivity();
    }
    
    void set_boundary_conditions(
        py::array_t<uint8_t, py::array::c_style | py::array::forcecast> boundary_mask,
        py::array_t<uint8_t, py::array::c_style | py::array::forcecast> water_mask = py::none(),
        py::array_t<float> normal_vectors = py::none(),
        py::array_t<float> sdf_grid = py::none(),
        py::array_t<float> filter_b = py::none(),
        py::array_t<float> filter_a = py::none(),
        int filter_order = 0,
        bool use_dif = false,
        bool use_ibm = false,
        bool use_rigid = false
    ) {
        int nx, ny, nz;
        solver_.get_grid_size(nx, ny, nz);
        
        // 入力の検証
        if (boundary_mask.ndim() != 3) {
            throw std::runtime_error("boundary_mask must be 3D array (nz, ny, nx)");
        }
        if (boundary_mask.shape(0) != nz || boundary_mask.shape(1) != ny || boundary_mask.shape(2) != nx) {
            throw std::runtime_error("boundary_mask shape does not match grid size");
        }
        
        // 境界マスクを1次元配列に変換
        // std::vector<bool>は特殊化されているため、std::vector<uint8_t>を使用
        auto mask_buf = boundary_mask.unchecked<3>();
        std::vector<uint8_t> boundary_mask_vec(nx * ny * nz);
        for (int k = 0; k < nz; ++k) {
            for (int j = 0; j < ny; ++j) {
                for (int i = 0; i < nx; ++i) {
                    int linear_idx = i + j * nx + k * nx * ny;
                    boundary_mask_vec[linear_idx] = mask_buf(k, j, i) ? 1 : 0;
                }
            }
        }
        
        // Pass as uint8_t (0/1) to avoid relying on bool ABI/aliasing.
        const uint8_t* boundary_mask_ptr = boundary_mask_vec.data();

        // Water mask (optional).
        const uint8_t* water_mask_ptr = nullptr;
        std::vector<uint8_t> water_mask_vec;
        if (!water_mask.is_none() && water_mask.ndim() > 0) {
            if (water_mask.ndim() != 3) {
                throw std::runtime_error("water_mask must be 3D array (nz, ny, nx)");
            }
            if (water_mask.shape(0) != nz || water_mask.shape(1) != ny || water_mask.shape(2) != nx) {
                throw std::runtime_error("water_mask shape does not match grid size");
            }

            auto water_buf = water_mask.unchecked<3>();
            water_mask_vec.resize(nx * ny * nz);
            for (int k = 0; k < nz; ++k) {
                for (int j = 0; j < ny; ++j) {
                    for (int i = 0; i < nx; ++i) {
                        int linear_idx = i + j * nx + k * nx * ny;
                        water_mask_vec[linear_idx] = water_buf(k, j, i) ? 1 : 0;
                    }
                }
            }
            water_mask_ptr = water_mask_vec.data();
        }
        
        // 法線ベクトルの変換（オプション）
        const float* normal_vectors_ptr = nullptr;
        std::vector<float> normal_vectors_vec;
        // py::array_tがNoneの場合、ndim()を呼ぶとエラーになる可能性があるため、先にis_none()をチェック
        if (!normal_vectors.is_none() && normal_vectors.ndim() > 0) {
            if (normal_vectors.ndim() != 4 || normal_vectors.shape(3) != 3) {
                throw std::runtime_error("normal_vectors must be 4D array (nz, ny, nx, 3)");
            }
            if (normal_vectors.shape(0) != nz || normal_vectors.shape(1) != ny || normal_vectors.shape(2) != nx) {
                throw std::runtime_error("normal_vectors shape does not match grid size");
            }
            
            auto normal_buf = normal_vectors.unchecked<4>();
            normal_vectors_vec.resize(nx * ny * nz * 3);
            for (int k = 0; k < nz; ++k) {
                for (int j = 0; j < ny; ++j) {
                    for (int i = 0; i < nx; ++i) {
                        int linear_idx = i + j * nx + k * nx * ny;
                        normal_vectors_vec[linear_idx * 3 + 0] = normal_buf(k, j, i, 0);
                        normal_vectors_vec[linear_idx * 3 + 1] = normal_buf(k, j, i, 1);
                        normal_vectors_vec[linear_idx * 3 + 2] = normal_buf(k, j, i, 2);
                    }
                }
            }
            normal_vectors_ptr = normal_vectors_vec.data();
        }
        
        // SDFグリッドの変換（オプション）
        const float* sdf_grid_ptr = nullptr;
        std::vector<float> sdf_grid_vec;
        // py::array_tがNoneの場合、ndim()を呼ぶとエラーになる可能性があるため、先にis_none()をチェック
        if (!sdf_grid.is_none() && sdf_grid.ndim() > 0) {
            if (sdf_grid.ndim() != 3) {
                throw std::runtime_error("sdf_grid must be 3D array (nz, ny, nx)");
            }
            if (sdf_grid.shape(0) != nz || sdf_grid.shape(1) != ny || sdf_grid.shape(2) != nx) {
                throw std::runtime_error("sdf_grid shape does not match grid size");
            }
            
            auto sdf_buf = sdf_grid.unchecked<3>();
            sdf_grid_vec.resize(nx * ny * nz);
            for (int k = 0; k < nz; ++k) {
                for (int j = 0; j < ny; ++j) {
                    for (int i = 0; i < nx; ++i) {
                        int linear_idx = i + j * nx + k * nx * ny;
                        sdf_grid_vec[linear_idx] = sdf_buf(k, j, i);
                    }
                }
            }
            sdf_grid_ptr = sdf_grid_vec.data();
        }
        
        // フィルタ係数の変換（オプション）
        const float* filter_b_ptr = nullptr;
        const float* filter_a_ptr = nullptr;
        std::vector<float> filter_b_vec, filter_a_vec;
        if (!filter_b.is_none() && !filter_a.is_none() && filter_order > 0) {
            if (filter_b.ndim() != 1 || filter_a.ndim() != 1) {
                throw std::runtime_error("filter_b and filter_a must be 1D arrays");
            }
            if (filter_b.shape(0) != filter_order + 1 || filter_a.shape(0) != filter_order + 1) {
                throw std::runtime_error("filter_b and filter_a size must be filter_order + 1");
            }
            
            auto filter_b_buf = filter_b.unchecked<1>();
            auto filter_a_buf = filter_a.unchecked<1>();
            filter_b_vec.resize(filter_order + 1);
            filter_a_vec.resize(filter_order + 1);
            for (int i = 0; i <= filter_order; ++i) {
                filter_b_vec[i] = filter_b_buf(i);
                filter_a_vec[i] = filter_a_buf(i);
            }
            filter_b_ptr = filter_b_vec.data();
            filter_a_ptr = filter_a_vec.data();
        }
        
        solver_.set_boundary_conditions(
            boundary_mask_ptr,
            water_mask_ptr,
            normal_vectors_ptr,
            sdf_grid_ptr,
            filter_b_ptr,
            filter_a_ptr,
            filter_order,
            use_dif,
            use_ibm,
            use_rigid
        );
    }
    
    void apply_boundary_conditions() {
        solver_.apply_boundary_conditions();
    }
    
    void inject_soft_source_time_series(
        int x, int y, int z,
        py::array_t<float> waveform,
        int current_sample_index
    ) {
        // 入力の検証
        if (waveform.ndim() != 1) {
            throw std::runtime_error("waveform must be 1D array");
        }
        
        int num_samples = static_cast<int>(waveform.shape(0));
        auto waveform_buf = waveform.unchecked<1>();
        
        // NumPy配列からC++の配列に変換
        std::vector<float> waveform_vec(num_samples);
        for (int i = 0; i < num_samples; ++i) {
            waveform_vec[i] = waveform_buf(i);
        }
        
        solver_.inject_soft_source_time_series(
            x, y, z,
            waveform_vec.data(),
            num_samples,
            current_sample_index
        );
    }
    
    void inject_multiple_soft_sources(
        py::array_t<int> source_x,
        py::array_t<int> source_y,
        py::array_t<int> source_z,
        py::array_t<float> source_values
    ) {
        // 入力の検証
        if (source_x.ndim() != 1 || source_y.ndim() != 1 || 
            source_z.ndim() != 1 || source_values.ndim() != 1) {
            throw std::runtime_error("All source arrays must be 1D arrays");
        }
        
        size_t num_sources = source_x.shape(0);
        if (source_y.shape(0) != num_sources || source_z.shape(0) != num_sources ||
            source_values.shape(0) != num_sources) {
            throw std::runtime_error("All source arrays must have the same size");
        }
        
        auto x_buf = source_x.unchecked<1>();
        auto y_buf = source_y.unchecked<1>();
        auto z_buf = source_z.unchecked<1>();
        auto values_buf = source_values.unchecked<1>();
        
        std::vector<int> source_x_vec(num_sources);
        std::vector<int> source_y_vec(num_sources);
        std::vector<int> source_z_vec(num_sources);
        std::vector<float> source_values_vec(num_sources);
        
        for (size_t i = 0; i < num_sources; ++i) {
            source_x_vec[i] = x_buf(i);
            source_y_vec[i] = y_buf(i);
            source_z_vec[i] = z_buf(i);
            source_values_vec[i] = values_buf(i);
        }
        
        solver_.inject_multiple_soft_sources(
            source_x_vec,
            source_y_vec,
            source_z_vec,
            source_values_vec
        );
    }
    
    float get_pressure_at_position(int x, int y, int z) {
        float value;
        solver_.get_pressure_at_position(x, y, z, value);
        return value;
    }

    py::array_t<float> get_pressure_at_positions(
        py::array_t<int, py::array::c_style | py::array::forcecast> listener_positions
    ) {
        if (listener_positions.ndim() != 2 || listener_positions.shape(1) != 3) {
            throw std::runtime_error("listener_positions must be 2D array (N, 3)");
        }

        py::ssize_t num_listeners = listener_positions.shape(0);
        auto positions_buf = listener_positions.unchecked<2>();

        std::vector<int> positions;
        positions.reserve(static_cast<size_t>(num_listeners) * 3);
        for (py::ssize_t i = 0; i < num_listeners; ++i) {
            positions.push_back(positions_buf(i, 0));
            positions.push_back(positions_buf(i, 1));
            positions.push_back(positions_buf(i, 2));
        }

        std::vector<float> output;
        solver_.get_pressure_at_positions(positions, output);

        auto result = py::array_t<float>(num_listeners);
        auto out_buf = result.mutable_unchecked<1>();
        for (py::ssize_t i = 0; i < num_listeners; ++i) {
            out_buf(i) = output[i];
        }
        return result;
    }

    py::array_t<float> get_pressure_at_positions_world(
        py::array_t<float, py::array::c_style | py::array::forcecast> positions_xyz,
        py::tuple origin = py::make_tuple(0.0f, 0.0f, 0.0f)
    ) {
        if (positions_xyz.ndim() != 2 || positions_xyz.shape(1) != 3) {
            throw std::runtime_error("positions_xyz must be 2D array (N, 3)");
        }
        if (origin.size() != 3) {
            throw std::runtime_error("origin must be a 3-tuple (ox, oy, oz)");
        }

        float origin_x = origin[0].cast<float>();
        float origin_y = origin[1].cast<float>();
        float origin_z = origin[2].cast<float>();

        py::ssize_t num_listeners = positions_xyz.shape(0);
        auto positions_buf = positions_xyz.unchecked<2>();

        std::vector<float> positions;
        positions.reserve(static_cast<size_t>(num_listeners) * 3);
        for (py::ssize_t i = 0; i < num_listeners; ++i) {
            positions.push_back(positions_buf(i, 0));
            positions.push_back(positions_buf(i, 1));
            positions.push_back(positions_buf(i, 2));
        }

        std::vector<float> output;
        solver_.get_pressure_at_positions_world(
            positions,
            output,
            origin_x,
            origin_y,
            origin_z
        );

        auto result = py::array_t<float>(num_listeners);
        auto out_buf = result.mutable_unchecked<1>();
        for (py::ssize_t i = 0; i < num_listeners; ++i) {
            out_buf(i) = output[i];
        }
        return result;
    }
    
    // 注意: デバイスメモリポインタを返すメソッド（内部使用のみ）
    // Pythonから直接使用するのは推奨されません
    size_t get_current_pressure_ptr() const {
        return reinterpret_cast<size_t>(solver_.get_current_pressure_ptr());
    }

    size_t get_current_pressure_ptr_handle() const {
        return solver_.get_current_pressure_ptr_handle();
    }
    
private:
    FDTDSolver solver_;
};

// Python module definition
PYBIND11_MODULE(fdtd_module, m) {
    m.doc() = "Phase 3: FDTD solver module (27-point IWB scheme with CUDA)";
    
    py::class_<FDTDSolverPy>(m, "FDTDSolver")
        .def(py::init<int, int, int, float, float, float, float, float>(),
             "Initialize FDTD solver",
             py::arg("nx"), py::arg("ny"), py::arg("nz"),
             py::arg("dx"), py::arg("dy"), py::arg("dz"),
             py::arg("dt"), py::arg("sound_speed"))
        .def("update", &FDTDSolverPy::update,
             "Update pressure field for one time step",
             py::arg("apply_boundary") = true)
        .def("inject_source", &FDTDSolverPy::inject_source,
             "Inject point source",
             py::arg("x"), py::arg("y"), py::arg("z"), py::arg("value"))
        .def("inject_source_gaussian", &FDTDSolverPy::inject_source_gaussian,
             "Inject Gaussian source",
             py::arg("x"), py::arg("y"), py::arg("z"), py::arg("value"),
             py::arg("sigma") = 1.0f)
        .def("get_pressure", &FDTDSolverPy::get_pressure,
             "Get pressure field (shape: (nz, ny, nx))")
        .def("set_pressure", &FDTDSolverPy::set_pressure,
             "Set pressure field (shape: (nz, ny, nx))",
             py::arg("pressure"))
        .def("get_grid_size", &FDTDSolverPy::get_grid_size,
             "Get grid size (nx, ny, nz)")
        .def("get_grid_spacing", &FDTDSolverPy::get_grid_spacing,
             "Get grid spacing (dx, dy, dz)")
        .def("get_time_step", &FDTDSolverPy::get_time_step,
             "Get time step dt")
        .def("get_sound_speed", &FDTDSolverPy::get_sound_speed,
             "Get sound speed")
        .def("get_effective_sound_speed", &FDTDSolverPy::get_effective_sound_speed,
             "Get effective sound speed (after stability clamp)")
        .def("set_global_damping", &FDTDSolverPy::set_global_damping,
             "Set uniform damping coefficient sigma [1/s]",
             py::arg("damping"))
        .def("get_global_damping", &FDTDSolverPy::get_global_damping,
             "Get uniform damping coefficient sigma [1/s]")
        .def("set_sound_diffusivity", &FDTDSolverPy::set_sound_diffusivity,
             "Set sound diffusivity b [m^2/s] for frequency-dependent damping",
             py::arg("diffusivity"))
        .def("get_sound_diffusivity", &FDTDSolverPy::get_sound_diffusivity,
             "Get sound diffusivity b [m^2/s]")
        .def("set_boundary_conditions", &FDTDSolverPy::set_boundary_conditions,
             "Set boundary conditions",
             py::arg("boundary_mask"),
             py::arg("water_mask") = py::none(),
             py::arg("normal_vectors") = py::none(),
             py::arg("sdf_grid") = py::none(),
             py::arg("filter_b") = py::none(),
             py::arg("filter_a") = py::none(),
             py::arg("filter_order") = 0,
             py::arg("use_dif") = false,
             py::arg("use_ibm") = false,
             py::arg("use_rigid") = false)
        .def("apply_boundary_conditions", &FDTDSolverPy::apply_boundary_conditions,
             "Apply boundary conditions (called automatically after update)")
        .def("inject_soft_source_time_series", &FDTDSolverPy::inject_soft_source_time_series,
             "Inject soft source with time series data",
             py::arg("x"), py::arg("y"), py::arg("z"),
             py::arg("waveform"), py::arg("current_sample_index"))
        .def("inject_multiple_soft_sources", &FDTDSolverPy::inject_multiple_soft_sources,
             "Inject multiple soft sources",
             py::arg("source_x"), py::arg("source_y"), py::arg("source_z"),
             py::arg("source_values"))
        .def("get_pressure_at_position", &FDTDSolverPy::get_pressure_at_position,
             "Get pressure value at specified position",
             py::arg("x"), py::arg("y"), py::arg("z"))
        .def("get_pressure_at_positions", &FDTDSolverPy::get_pressure_at_positions,
             "Get pressure values at listener positions (Nx3 grid coordinates)",
             py::arg("listener_positions"))
        .def("get_pressure_at_positions_world", &FDTDSolverPy::get_pressure_at_positions_world,
             "Get pressure values at positions in world coordinates (Nx3) with origin",
             py::arg("positions_xyz"),
             py::arg("origin") = py::make_tuple(0.0f, 0.0f, 0.0f))
        .def("get_current_pressure_ptr", &FDTDSolverPy::get_current_pressure_ptr,
             "Get current pressure field device pointer (for internal use only)")
        .def("get_current_pressure_ptr_handle", &FDTDSolverPy::get_current_pressure_ptr_handle,
             "Get a handle that tracks the current pressure pointer (audio integration)");
}

