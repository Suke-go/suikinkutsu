/**
 * Task 3.2: 27点IWBスキームのCUDA実装
 * 
 * Kowalczyk et al. (2011) の27点補間広帯域（IWB）スキームを実装します。
 * このスキームは数値分散を最小化し、等方性の高い音波伝搬を実現します。
 */

#include "fdtd_solver.h"
#include <cuda_runtime.h>
#include <cmath>
#include <stdexcept>
#include <vector>
#include <algorithm>
#include <sstream>
#include <string>

// 境界条件カーネルはcuda_boundary_conditions.cuで定義されており、
// 同じライブラリにリンクされるため、直接呼び出すことができます。
// CUDAカーネルは__global__関数なので、<<<...>>>構文で呼び出します。

// 境界条件カーネルの前方宣言（cuda_boundary_conditions.cuで定義）
extern __global__ void apply_boundary_conditions_kernel(
    const float* __restrict__ p_input,
    float* __restrict__ p_output,
    const uint8_t* __restrict__ boundary_mask,
    const float* __restrict__ normal_vectors,
    const float* __restrict__ filter_b,
    const float* __restrict__ filter_a,
    int filter_order,
    float* __restrict__ filter_state_x,
    float* __restrict__ filter_state_y,
    float* __restrict__ boundary_vn,
    float dx, float dy, float dz,
    float dt, float sound_speed,
    int nx, int ny, int nz,
    bool use_dif,
    bool use_ibm
);

extern __global__ void apply_boundary_updates_kernel(
    float* __restrict__ p_current,
    const float* __restrict__ p_boundary,
    const uint8_t* __restrict__ boundary_mask,
    int nx, int ny, int nz
);

extern __global__ void apply_rigid_boundary_kernel(
    float* __restrict__ p_current,
    const uint8_t* __restrict__ boundary_mask,
    const float* __restrict__ normal_vectors,
    int nx, int ny, int nz
);

extern __global__ void apply_ibm_boundary_kernel(
    float* __restrict__ p_current,
    const uint8_t* __restrict__ boundary_mask,
    const float* __restrict__ sdf_grid,
    const float* __restrict__ normal_vectors,
    float dx, float dy, float dz,
    int nx, int ny, int nz
);

// ソフトソース注入カーネルの前方宣言（cuda_source_injection.cuで定義）
extern __global__ void inject_soft_source_kernel(
    float* __restrict__ p_new,
    int idx,
    float source_value
);

extern __global__ void inject_multiple_soft_sources_kernel(
    float* __restrict__ p_new,
    const int* __restrict__ source_indices,
    const float* __restrict__ source_values,
    int num_sources
);

extern __global__ void inject_soft_sources_time_series_kernel(
    float* __restrict__ p_new,
    const int* __restrict__ source_indices,
    const float* __restrict__ source_waveform_values,
    int num_sources
);

extern __global__ void get_pressure_at_positions_kernel(
    const float* __restrict__ pressure,
    const int* __restrict__ listener_positions,
    float* __restrict__ output,
    int num_listeners,
    int nx, int ny, int nz
);

// CUDAエラーチェックマクロ
#define CUDA_CHECK(call) \
    do { \
        cudaError_t err = call; \
        if (err != cudaSuccess) { \
            throw std::runtime_error("CUDA error: " + std::string(cudaGetErrorString(err))); \
        } \
    } while(0)

// 27点IWBスキームのKowalczyk係数
// これらの係数は、数値分散を最小化するように最適化されています
namespace {
    // 標準的な係数（文献値）
    const float DEFAULT_COEFF_A = 0.5f;
    const float DEFAULT_COEFF_B = 0.25f;
    const float DEFAULT_COEFF_C = 0.125f;
}

/**
 * 点ソース注入カーネル
 * 
 * 指定された位置の圧力場に値を加算します。
 * 複数のソースが同じグリッド点に影響する場合を考慮して、アトミック加算を使用します。
 * 
 * @param p_current: 現在の圧力場（デバイスメモリ、in/out）
 * @param idx: 1次元インデックス（x + y*nx + z*nx*ny）
 * @param value: 注入する値
 */
__global__ void inject_source_point_kernel(
    float* __restrict__ p_current,
    int idx,
    float value
) {
    // アトミック加算で圧力場を更新
    atomicAdd(&p_current[idx], value);
}

/**
 * ガウス分布ソース注入カーネル
 * 
 * 指定された中心位置からガウス分布に従って圧力場に値を加算します。
 * 複数のソースが同じグリッド点に影響する場合を考慮して、アトミック加算を使用します。
 * 
 * @param p_current: 現在の圧力場（デバイスメモリ、in/out）
 * @param source_x, source_y, source_z: ソース中心位置
 * @param source_value: ソースの値（中心での値）
 * @param two_sigma_sq: 2σ²（計算効率化のため事前計算）
 * @param nx, ny, nz: グリッドサイズ
 * @param x_min, x_max, y_min, y_max, z_min, z_max: 影響範囲の境界
 */
__global__ void inject_source_gaussian_kernel(
    float* __restrict__ p_current,
    int source_x, int source_y, int source_z,
    float source_value,
    float two_sigma_sq,
    int nx, int ny, int nz,
    int x_min, int x_max,
    int y_min, int y_max,
    int z_min, int z_max
) {
    // グリッドポイントのインデックス計算
    // 影響範囲内の各グリッド点に対して1スレッドを割り当て
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    
    // 影響範囲のサイズを計算
    int size_x = x_max - x_min + 1;
    int size_y = y_max - y_min + 1;
    int size_z = z_max - z_min + 1;
    int total_points = size_x * size_y * size_z;
    
    // すべてのグリッドポイントを処理するまでループ
    while (idx < total_points) {
        // 線形インデックスから3D座標への変換
        int local_z = idx / (size_x * size_y);
        int remainder = idx % (size_x * size_y);
        int local_y = remainder / size_x;
        int local_x = remainder % size_x;
        
        int i = x_min + local_x;
        int j = y_min + local_y;
        int k = z_min + local_z;
        
        // グリッド境界内かチェック
        if (i >= 0 && i < nx && j >= 0 && j < ny && k >= 0 && k < nz) {
            // ソース中心からの距離の2乗
            float dx = static_cast<float>(i - source_x);
            float dy = static_cast<float>(j - source_y);
            float dz = static_cast<float>(k - source_z);
            float dist_sq = dx * dx + dy * dy + dz * dz;
            
            // ガウス重みを計算
            // exp(-r²/(2σ²)) = exp(-dist_sq / two_sigma_sq)
            float weight = source_value * expf(-dist_sq / two_sigma_sq);
            
            // 1次元インデックスへの変換
            int linear_idx = i + j * nx + k * nx * ny;
            
            // アトミック加算で圧力場を更新
            // 複数のソースが同じグリッド点に影響する場合に対応
            atomicAdd(&p_current[linear_idx], weight);
        }
        
        // 次のグリッドポイントに進む
        idx += blockDim.x * gridDim.x;
    }
}

/**
 * 27点IWBスキームによる圧力場の更新カーネル
 * 
 * 更新式:
 * u_l^{n+1} = 2u_l^n - u_l^{n-1} + λ² [a·Σ_axial + b·Σ_planar + c·Σ_cubic]
 * 
 * ここで:
 * - Σ_axial: 軸方向の6近傍（±x, ±y, ±z）
 * - Σ_planar: 平面方向の12近傍（±x±y, ±x±z, ±y±z）
 * - Σ_cubic: 立方体方向の8近傍（±x±y±z）
 */
__global__ void update_pressure_iwb_kernel(
    const float* __restrict__ p_old,      // u^{n-1}
    const float* __restrict__ p_current,  // u^n
    float* __restrict__ p_new,            // u^{n+1}
    int nx, int ny, int nz,
    float lambda_sq,
    float coeff_a,  // 軸方向の係数
    float coeff_b,  // 平面方向の係数
    float coeff_c,  // 立方体方向の係数
    float damping_dt,  // sigma * dt for uniform damping
    float diffusion_coeff  // b * dt / dx^2 scaled for IWB
) {
    // グリッドインデックス
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;
    
    // 境界チェック
    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }
    
    // 1次元インデックスへの変換
    int idx = i + j * nx + k * nx * ny;
    
    // 現在の値
    float u_center = p_current[idx];
    float u_old = p_old[idx];
    
    // 軸方向の6近傍（±x, ±y, ±z）
    float sum_axial = 0.0f;
    sum_axial += p_current[(i+1) + j * nx + k * nx * ny] - u_center;  // +x
    sum_axial += p_current[(i-1) + j * nx + k * nx * ny] - u_center;  // -x
    sum_axial += p_current[i + (j+1) * nx + k * nx * ny] - u_center;  // +y
    sum_axial += p_current[i + (j-1) * nx + k * nx * ny] - u_center;  // -y
    sum_axial += p_current[i + j * nx + (k+1) * nx * ny] - u_center;  // +z
    sum_axial += p_current[i + j * nx + (k-1) * nx * ny] - u_center;  // -z
    
    // 平面方向の12近傍（±x±y, ±x±z, ±y±z）
    float sum_planar = 0.0f;
    // xy平面
    sum_planar += p_current[(i+1) + (j+1) * nx + k * nx * ny] - u_center;  // +x+y
    sum_planar += p_current[(i+1) + (j-1) * nx + k * nx * ny] - u_center;  // +x-y
    sum_planar += p_current[(i-1) + (j+1) * nx + k * nx * ny] - u_center;  // -x+y
    sum_planar += p_current[(i-1) + (j-1) * nx + k * nx * ny] - u_center;  // -x-y
    // xz平面
    sum_planar += p_current[(i+1) + j * nx + (k+1) * nx * ny] - u_center;  // +x+z
    sum_planar += p_current[(i+1) + j * nx + (k-1) * nx * ny] - u_center;  // +x-z
    sum_planar += p_current[(i-1) + j * nx + (k+1) * nx * ny] - u_center;  // -x+z
    sum_planar += p_current[(i-1) + j * nx + (k-1) * nx * ny] - u_center;  // -x-z
    // yz平面
    sum_planar += p_current[i + (j+1) * nx + (k+1) * nx * ny] - u_center;  // +y+z
    sum_planar += p_current[i + (j+1) * nx + (k-1) * nx * ny] - u_center;  // +y-z
    sum_planar += p_current[i + (j-1) * nx + (k+1) * nx * ny] - u_center;  // -y+z
    sum_planar += p_current[i + (j-1) * nx + (k-1) * nx * ny] - u_center;  // -y-z
    
    // 立方体方向の8近傍（±x±y±z）
    float sum_cubic = 0.0f;
    sum_cubic += p_current[(i+1) + (j+1) * nx + (k+1) * nx * ny] - u_center;  // +x+y+z
    sum_cubic += p_current[(i+1) + (j+1) * nx + (k-1) * nx * ny] - u_center;  // +x+y-z
    sum_cubic += p_current[(i+1) + (j-1) * nx + (k+1) * nx * ny] - u_center;  // +x-y+z
    sum_cubic += p_current[(i+1) + (j-1) * nx + (k-1) * nx * ny] - u_center;  // +x-y-z
    sum_cubic += p_current[(i-1) + (j+1) * nx + (k+1) * nx * ny] - u_center;  // -x+y+z
    sum_cubic += p_current[(i-1) + (j+1) * nx + (k-1) * nx * ny] - u_center;  // -x+y-z
    sum_cubic += p_current[(i-1) + (j-1) * nx + (k+1) * nx * ny] - u_center;  // -x-y+z
    sum_cubic += p_current[(i-1) + (j-1) * nx + (k-1) * nx * ny] - u_center;  // -x-y-z
    
    float laplacian_current = coeff_a * sum_axial + coeff_b * sum_planar + coeff_c * sum_cubic;
    float laplacian_term = lambda_sq * laplacian_current;
    if (diffusion_coeff > 0.0f) {
        float sum_axial_old = 0.0f;
        sum_axial_old += p_old[(i+1) + j * nx + k * nx * ny] - u_old;
        sum_axial_old += p_old[(i-1) + j * nx + k * nx * ny] - u_old;
        sum_axial_old += p_old[i + (j+1) * nx + k * nx * ny] - u_old;
        sum_axial_old += p_old[i + (j-1) * nx + k * nx * ny] - u_old;
        sum_axial_old += p_old[i + j * nx + (k+1) * nx * ny] - u_old;
        sum_axial_old += p_old[i + j * nx + (k-1) * nx * ny] - u_old;

        float sum_planar_old = 0.0f;
        sum_planar_old += p_old[(i+1) + (j+1) * nx + k * nx * ny] - u_old;
        sum_planar_old += p_old[(i+1) + (j-1) * nx + k * nx * ny] - u_old;
        sum_planar_old += p_old[(i-1) + (j+1) * nx + k * nx * ny] - u_old;
        sum_planar_old += p_old[(i-1) + (j-1) * nx + k * nx * ny] - u_old;
        sum_planar_old += p_old[(i+1) + j * nx + (k+1) * nx * ny] - u_old;
        sum_planar_old += p_old[(i+1) + j * nx + (k-1) * nx * ny] - u_old;
        sum_planar_old += p_old[(i-1) + j * nx + (k+1) * nx * ny] - u_old;
        sum_planar_old += p_old[(i-1) + j * nx + (k-1) * nx * ny] - u_old;
        sum_planar_old += p_old[i + (j+1) * nx + (k+1) * nx * ny] - u_old;
        sum_planar_old += p_old[i + (j+1) * nx + (k-1) * nx * ny] - u_old;
        sum_planar_old += p_old[i + (j-1) * nx + (k+1) * nx * ny] - u_old;
        sum_planar_old += p_old[i + (j-1) * nx + (k-1) * nx * ny] - u_old;

        float sum_cubic_old = 0.0f;
        sum_cubic_old += p_old[(i+1) + (j+1) * nx + (k+1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i+1) + (j+1) * nx + (k-1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i+1) + (j-1) * nx + (k+1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i+1) + (j-1) * nx + (k-1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i-1) + (j+1) * nx + (k+1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i-1) + (j+1) * nx + (k-1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i-1) + (j-1) * nx + (k+1) * nx * ny] - u_old;
        sum_cubic_old += p_old[(i-1) + (j-1) * nx + (k-1) * nx * ny] - u_old;

        float laplacian_old = coeff_a * sum_axial_old + coeff_b * sum_planar_old + coeff_c * sum_cubic_old;
        laplacian_term += diffusion_coeff * (laplacian_current - laplacian_old);
    }
    if (damping_dt > 0.0f) {
        float numerator = 2.0f * u_center - (1.0f - damping_dt) * u_old + laplacian_term;
        p_new[idx] = numerator / (1.0f + damping_dt);
    } else {
        p_new[idx] = 2.0f * u_center - u_old + laplacian_term;
    }
}

/**
 * FDTDSolverクラスの実装
 */

FDTDSolver::FDTDSolver(int nx, int ny, int nz,
                       float dx, float dy, float dz,
                       float dt, float sound_speed)
    : nx_(nx), ny_(ny), nz_(nz)
    , dx_(dx), dy_(dy), dz_(dz)
    , dt_(dt), sound_speed_(sound_speed)
    , damping_(0.0f)
    , diffusivity_(0.0f)
    , d_p_old_(nullptr), d_p_current_(nullptr), d_p_new_(nullptr)
    , d_boundary_mask_(nullptr), d_boundary_mask_water_(nullptr), d_normal_vectors_(nullptr), d_sdf_grid_(nullptr)
    , d_filter_b_(nullptr), d_filter_a_(nullptr), d_boundary_vn_(nullptr)
    , d_boundary_pressure_(nullptr)
    , filter_order_(0), use_dif_(false), use_ibm_(false), use_rigid_(false)
    , boundary_conditions_set_(false)
    , d_filter_state_x_(nullptr), d_filter_state_y_(nullptr)
    , num_boundary_nodes_(0)
{
    // パラメータの妥当性チェック
    if (nx < 3 || ny < 3 || nz < 3) {
        std::ostringstream oss;
        oss << "Grid size must be at least 3 in each dimension. "
            << "Got: (" << nx << ", " << ny << ", " << nz << ")";
        throw std::invalid_argument(oss.str());
    }
    if (dx <= 0 || dy <= 0 || dz <= 0) {
        std::ostringstream oss;
        oss << "Grid spacing must be positive. "
            << "Got: (" << dx << ", " << dy << ", " << dz << ")";
        throw std::invalid_argument(oss.str());
    }
    if (dt <= 0) {
        std::ostringstream oss;
        oss << "Time step must be positive. Got: " << dt;
        throw std::invalid_argument(oss.str());
    }
    if (sound_speed <= 0) {
        std::ostringstream oss;
        oss << "Sound speed must be positive. Got: " << sound_speed;
        throw std::invalid_argument(oss.str());
    }
    
    // CFL条件のチェック（簡易版）
    // CFL条件: c*dt/dx <= 1 (安定性のため)
    float max_dx = std::max({dx, dy, dz});
    float cfl = sound_speed * dt / max_dx;
    if (cfl > 1.0f) {
        std::ostringstream oss;
        oss << "CFL condition violated: c*dt/dx = " << cfl
            << " > 1.0 (must be <= 1.0 for stability). "
            << "Consider reducing dt or increasing grid spacing.";
        throw std::invalid_argument(oss.str());
    }
    
    // λ²の計算（等方性グリッドを仮定: dx = dy = dz）
    // 非等方グリッドの場合、各方向で異なるλ²を計算する必要があるが、
    // 27点IWBスキームでは等方性を仮定した実装が一般的
    // 注意: dx, dy, dzが大きく異なる場合（例: max/min > 1.5）、
    // 等方性を仮定した計算による誤差が増加する可能性があります
    // Kowalczyk coefficients
    calculate_iwb_coefficients();

    const float stencil_scale = coeff_a_ + 4.0f * coeff_b_ + 4.0f * coeff_c_;
    if (stencil_scale <= 0.0f) {
        throw std::invalid_argument("IWB stencil_scale must be positive");
    }
    const float stencil_max = 6.0f * coeff_a_ + 12.0f * coeff_b_ + 8.0f * coeff_c_;
    if (stencil_max <= 0.0f) {
        throw std::invalid_argument("IWB stencil_max must be positive");
    }

    const float lambda = sound_speed * dt / dx_;
    const float lambda_sq_physical = (lambda * lambda) / stencil_scale;
    const float lambda_sq_stable = 1.0f / stencil_max;
    // Clamp lambda^2 to the stability limit to avoid exponential growth at high CFL.
    lambda_sq_ = std::min(lambda_sq_physical, lambda_sq_stable);
    
    // メモリの割り当て
    allocate_memory();
}

FDTDSolver::~FDTDSolver() {
    free_boundary_memory();
    free_memory();
}

void FDTDSolver::calculate_iwb_coefficients() {
    // 標準的なKowalczyk係数を使用
    // より高度な実装では、グリッド間隔の比に応じて調整可能
    coeff_a_ = DEFAULT_COEFF_A;
    coeff_b_ = DEFAULT_COEFF_B;
    coeff_c_ = DEFAULT_COEFF_C;
}

void FDTDSolver::allocate_memory() {
    size_t size = nx_ * ny_ * nz_ * sizeof(float);
    
    CUDA_CHECK(cudaMalloc(&d_p_old_, size));
    CUDA_CHECK(cudaMalloc(&d_p_current_, size));
    CUDA_CHECK(cudaMalloc(&d_p_new_, size));
    
    // メモリの初期化（ゼロクリア）
    CUDA_CHECK(cudaMemset(d_p_old_, 0, size));
    CUDA_CHECK(cudaMemset(d_p_current_, 0, size));
    CUDA_CHECK(cudaMemset(d_p_new_, 0, size));
    current_pressure_ptr_.store(d_p_current_, std::memory_order_release);
}

void FDTDSolver::free_memory() {
    current_pressure_ptr_.store(nullptr, std::memory_order_release);
    if (d_p_old_) {
        cudaFree(d_p_old_);
        d_p_old_ = nullptr;
    }
    if (d_p_current_) {
        cudaFree(d_p_current_);
        d_p_current_ = nullptr;
    }
    if (d_p_new_) {
        cudaFree(d_p_new_);
        d_p_new_ = nullptr;
    }

}

void FDTDSolver::update(bool apply_boundary) {
    // カーネル起動パラメータ
    dim3 block_size(8, 8, 4);  // 256スレッド/ブロック
    dim3 grid_size(
        (nx_ + block_size.x - 1) / block_size.x,
        (ny_ + block_size.y - 1) / block_size.y,
        (nz_ + block_size.z - 1) / block_size.z
    );
    
    // カーネルの起動
    float damping_dt = damping_ * dt_;
    float diffusion_coeff = 0.0f;
    if (diffusivity_ > 0.0f) {
        const float stencil_scale = coeff_a_ + 4.0f * coeff_b_ + 4.0f * coeff_c_;
        if (stencil_scale > 0.0f && dx_ > 0.0f && dt_ > 0.0f) {
            diffusion_coeff = (diffusivity_ * dt_) / (dx_ * dx_ * stencil_scale);
        }
    }
    update_pressure_iwb_kernel<<<grid_size, block_size>>>(
        d_p_old_,
        d_p_current_,
        d_p_new_,
        nx_, ny_, nz_,
        lambda_sq_,
        coeff_a_, coeff_b_, coeff_c_,
        damping_dt,
        diffusion_coeff
    );
    
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());
    
    // タイムステップの更新: old <- current, current <- new
    float* temp = d_p_old_;
    d_p_old_ = d_p_current_;
    d_p_current_ = d_p_new_;
    d_p_new_ = temp;
    current_pressure_ptr_.store(d_p_current_, std::memory_order_release);
    
    // 境界条件の適用
    if (apply_boundary && boundary_conditions_set_) {
        apply_boundary_conditions();
    }
}

float FDTDSolver::get_effective_sound_speed() const {
    if (dt_ <= 0.0f || dx_ <= 0.0f) {
        return sound_speed_;
    }
    const float stencil_scale = coeff_a_ + 4.0f * coeff_b_ + 4.0f * coeff_c_;
    if (stencil_scale <= 0.0f || lambda_sq_ <= 0.0f) {
        return sound_speed_;
    }
    return std::sqrt(lambda_sq_ * stencil_scale) * (dx_ / dt_);
}

void FDTDSolver::set_global_damping(float damping) {
    if (damping < 0.0f) {
        throw std::invalid_argument("damping must be non-negative");
    }
    damping_ = damping;
}

void FDTDSolver::set_sound_diffusivity(float diffusivity) {
    if (diffusivity < 0.0f) {
        throw std::invalid_argument("diffusivity must be non-negative");
    }
    diffusivity_ = diffusivity;
}

void FDTDSolver::inject_source(int x, int y, int z, float value) {
    // 境界チェック
    if (x < 0 || x >= nx_ || y < 0 || y >= ny_ || z < 0 || z >= nz_) {
        std::ostringstream oss;
        oss << "Source position (" << x << ", " << y << ", " << z
            << ") out of bounds [0, " << nx_ 
            << ") x [0, " << ny_ << ") x [0, " << nz_ << ")";
        throw std::out_of_range(oss.str());
    }
    
    // 1次元インデックスの計算
    int idx = x + y * nx_ + z * nx_ * ny_;
    
    // CUDAカーネルを使用してアトミック加算を実行
    // 1点だけの更新なので、カーネル起動のオーバーヘッドは最小限
    inject_source_point_kernel<<<1, 1>>>(d_p_current_, idx, value);
    
    // エラーチェック
    CUDA_CHECK(cudaGetLastError());
    
    // 同期（ソース注入は重要な操作なので確実に完了させる）
    CUDA_CHECK(cudaDeviceSynchronize());
}

void FDTDSolver::inject_source_gaussian(int x, int y, int z, float value, float sigma) {
    // 境界チェック
    if (x < 0 || x >= nx_ || y < 0 || y >= ny_ || z < 0 || z >= nz_) {
        std::ostringstream oss;
        oss << "Source position (" << x << ", " << y << ", " << z
            << ") out of bounds [0, " << nx_ 
            << ") x [0, " << ny_ << ") x [0, " << nz_ << ")";
        throw std::out_of_range(oss.str());
    }
    
    // sigmaの妥当性チェック
    if (sigma <= 0.0f) {
        std::ostringstream oss;
        oss << "Gaussian sigma must be positive. Got: " << sigma;
        throw std::invalid_argument(oss.str());
    }
    
    // ガウス分布の影響範囲（3σまで）
    // 3σで約99.7%のエネルギーが含まれるため、これ以上は無視可能
    int radius = static_cast<int>(std::ceil(3.0f * sigma));
    int x_min = std::max(0, x - radius);
    int x_max = std::min(nx_ - 1, x + radius);
    int y_min = std::max(0, y - radius);
    int y_max = std::min(ny_ - 1, y + radius);
    int z_min = std::max(0, z - radius);
    int z_max = std::min(nz_ - 1, z + radius);
    
    // ガウス分布パラメータの計算
    float sigma_sq = sigma * sigma;
    float two_sigma_sq = 2.0f * sigma_sq;
    
    // 影響範囲内のグリッドポイント数
    int size_x = x_max - x_min + 1;
    int size_y = y_max - y_min + 1;
    int size_z = z_max - z_min + 1;
    int total_points = size_x * size_y * size_z;
    
    if (total_points <= 0) {
        return;  // 影響範囲が空
    }
    
    // CUDAカーネル起動パラメータ
    // 1次元グリッドで影響範囲内のすべてのポイントを処理
    // 各スレッドが複数のポイントを処理する場合もある（グリッドストライドループ）
    const int threads_per_block = 256;
    int num_blocks = (total_points + threads_per_block - 1) / threads_per_block;
    
    // カーネルの起動
    inject_source_gaussian_kernel<<<num_blocks, threads_per_block>>>(
        d_p_current_,
        x, y, z,  // ソース中心位置
        value,    // ソースの値
        two_sigma_sq,  // 2σ²
        nx_, ny_, nz_,  // グリッドサイズ
        x_min, x_max,   // 影響範囲
        y_min, y_max,
        z_min, z_max
    );
    
    // エラーチェック（カーネル起動時のエラーを確認）
    CUDA_CHECK(cudaGetLastError());
    
    // 同期（オプション: カーネルが完了するまで待機）
    // ただし、パフォーマンスを最適化するため、必要でない限り非同期実行も可能
    CUDA_CHECK(cudaDeviceSynchronize());
}

void FDTDSolver::get_pressure(float* output) {
    if (output == nullptr) {
        throw std::invalid_argument("Output buffer cannot be nullptr");
    }
    
    size_t size = nx_ * ny_ * nz_ * sizeof(float);
    CUDA_CHECK(cudaMemcpy(
        output,
        d_p_current_,
        size,
        cudaMemcpyDeviceToHost
    ));
}

void FDTDSolver::set_pressure(const float* input) {
    if (input == nullptr) {
        throw std::invalid_argument("Input buffer cannot be nullptr");
    }
    
    size_t size = nx_ * ny_ * nz_ * sizeof(float);
    CUDA_CHECK(cudaMemcpy(
        d_p_current_,
        input,
        size,
        cudaMemcpyHostToDevice
    ));
}

void FDTDSolver::inject_soft_source_time_series(
    int x, int y, int z,
    const float* waveform,
    int num_samples,
    int current_sample_index
) {
    // 境界チェック
    if (x < 0 || x >= nx_ || y < 0 || y >= ny_ || z < 0 || z >= nz_) {
        std::ostringstream oss;
        oss << "Source position (" << x << ", " << y << ", " << z
            << ") out of bounds [0, " << nx_ 
            << ") x [0, " << ny_ << ") x [0, " << nz_ << ")";
        throw std::out_of_range(oss.str());
    }
    
    // インデックスのチェック
    if (current_sample_index < 0 || current_sample_index >= num_samples) {
        std::ostringstream oss;
        oss << "Sample index " << current_sample_index 
            << " out of range [0, " << num_samples << ")";
        throw std::out_of_range(oss.str());
    }
    
    if (waveform == nullptr) {
        throw std::invalid_argument("Waveform buffer cannot be nullptr");
    }
    
    // 1次元インデックスの計算
    int idx = x + y * nx_ + z * nx_ * ny_;
    
    // 現在のサンプル値を取得
    float source_value = waveform[current_sample_index];

    // After update() swap: d_p_current_=u^{n+1}, d_p_new_=u^{n-1}.
    // Apply soft source to the current field so it propagates.
    inject_soft_source_kernel<<<1, 1>>>(
        d_p_current_,  // u^{n+1} (in/out)
        idx,
        source_value
    );
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());
}

void FDTDSolver::inject_multiple_soft_sources(
    const std::vector<int>& source_x,
    const std::vector<int>& source_y,
    const std::vector<int>& source_z,
    const std::vector<float>& source_values
) {
    // 入力の検証
    size_t num_sources = source_x.size();
    if (num_sources != source_y.size() || num_sources != source_z.size() || 
        num_sources != source_values.size()) {
        throw std::invalid_argument("All source arrays must have the same size");
    }
    
    if (num_sources == 0) {
        return;  // 何もしない
    }
    
    // 境界チェック
    for (size_t i = 0; i < num_sources; ++i) {
        if (source_x[i] < 0 || source_x[i] >= nx_ ||
            source_y[i] < 0 || source_y[i] >= ny_ ||
            source_z[i] < 0 || source_z[i] >= nz_) {
            std::ostringstream oss;
            oss << "Source position (" << source_x[i] << ", " << source_y[i] 
                << ", " << source_z[i] << ") out of bounds";
            throw std::out_of_range(oss.str());
        }
    }
    
    // インデックス配列と値配列を準備
    std::vector<int> source_indices(num_sources);
    for (size_t i = 0; i < num_sources; ++i) {
        source_indices[i] = source_x[i] + source_y[i] * nx_ + source_z[i] * nx_ * ny_;
    }
    
    // デバイスメモリにコピー
    int* d_source_indices;
    float* d_source_values;
    
    CUDA_CHECK(cudaMalloc(&d_source_indices, num_sources * sizeof(int)));
    CUDA_CHECK(cudaMalloc(&d_source_values, num_sources * sizeof(float)));
    
    CUDA_CHECK(cudaMemcpy(d_source_indices, source_indices.data(), 
                         num_sources * sizeof(int), cudaMemcpyHostToDevice));
    CUDA_CHECK(cudaMemcpy(d_source_values, source_values.data(), 
                         num_sources * sizeof(float), cudaMemcpyHostToDevice));
    
    
    const int threads_per_block = 256;
    int num_blocks = (num_sources + threads_per_block - 1) / threads_per_block;
    
    // After update() swap: d_p_current_=u^{n+1}, d_p_new_=u^{n-1}.
    // Apply soft source to the current field so it propagates.
    inject_multiple_soft_sources_kernel<<<num_blocks, threads_per_block>>>(
        d_p_current_,  // u^{n+1} (in/out)
        d_source_indices,
        d_source_values,
        static_cast<int>(num_sources)
    );
    CUDA_CHECK(cudaGetLastError());
    CUDA_CHECK(cudaDeviceSynchronize());
    
    // メモリを解放
    CUDA_CHECK(cudaFree(d_source_indices));
    CUDA_CHECK(cudaFree(d_source_values));
}

void FDTDSolver::get_pressure_at_position(int x, int y, int z, float& value) {
    // 境界チェック
    if (x < 0 || x >= nx_ || y < 0 || y >= ny_ || z < 0 || z >= nz_) {
        std::ostringstream oss;
        oss << "Position (" << x << ", " << y << ", " << z
            << ") out of bounds [0, " << nx_ 
            << ") x [0, " << ny_ << ") x [0, " << nz_ << ")";
        throw std::out_of_range(oss.str());
    }
    
    // 1次元インデックスの計算
    int idx = x + y * nx_ + z * nx_ * ny_;
    
    // デバイスメモリからホストメモリにコピー（1要素のみ）
    CUDA_CHECK(cudaMemcpy(&value, &d_p_current_[idx], sizeof(float), 
                         cudaMemcpyDeviceToHost));
}

void FDTDSolver::get_pressure_at_positions(
    const std::vector<int>& listener_positions,
    std::vector<float>& output
) {
    if (listener_positions.size() % 3 != 0) {
        throw std::invalid_argument("listener_positions must be a flat array of x,y,z triplets");
    }

    int num_listeners = static_cast<int>(listener_positions.size() / 3);
    output.clear();
    if (num_listeners == 0) {
        return;
    }

    output.resize(num_listeners, 0.0f);

    int* d_positions = nullptr;
    float* d_output = nullptr;
    size_t positions_size = listener_positions.size() * sizeof(int);
    size_t output_size = output.size() * sizeof(float);

    CUDA_CHECK(cudaMalloc(&d_positions, positions_size));
    CUDA_CHECK(cudaMalloc(&d_output, output_size));

    CUDA_CHECK(cudaMemcpy(
        d_positions,
        listener_positions.data(),
        positions_size,
        cudaMemcpyHostToDevice
    ));

    const int threads_per_block = 256;
    int num_blocks = (num_listeners + threads_per_block - 1) / threads_per_block;

    get_pressure_at_positions_kernel<<<num_blocks, threads_per_block>>>(
        d_p_current_,
        d_positions,
        d_output,
        num_listeners,
        nx_, ny_, nz_
    );
    CUDA_CHECK(cudaGetLastError());

    CUDA_CHECK(cudaMemcpy(
        output.data(),
        d_output,
        output_size,
        cudaMemcpyDeviceToHost
    ));

    CUDA_CHECK(cudaFree(d_positions));
    CUDA_CHECK(cudaFree(d_output));
}

void FDTDSolver::get_pressure_at_positions_world(
    const std::vector<float>& positions_xyz,
    std::vector<float>& output,
    float origin_x,
    float origin_y,
    float origin_z
) {
    if (positions_xyz.size() % 3 != 0) {
        throw std::invalid_argument("positions_xyz must be a flat array of x,y,z triplets");
    }

    std::vector<int> grid_positions;
    grid_positions.reserve(positions_xyz.size());

    for (size_t i = 0; i < positions_xyz.size(); i += 3) {
        float x = positions_xyz[i + 0];
        float y = positions_xyz[i + 1];
        float z = positions_xyz[i + 2];

        int ix = static_cast<int>(std::lround((x - origin_x) / dx_));
        int iy = static_cast<int>(std::lround((y - origin_y) / dy_));
        int iz = static_cast<int>(std::lround((z - origin_z) / dz_));

        grid_positions.push_back(ix);
        grid_positions.push_back(iy);
        grid_positions.push_back(iz);
    }

    get_pressure_at_positions(grid_positions, output);
}

void FDTDSolver::free_boundary_memory() {
    if (d_boundary_mask_) {
        cudaFree(d_boundary_mask_);
        d_boundary_mask_ = nullptr;
    }
    if (d_boundary_mask_water_) {
        cudaFree(d_boundary_mask_water_);
        d_boundary_mask_water_ = nullptr;
    }
    if (d_normal_vectors_) {
        cudaFree(d_normal_vectors_);
        d_normal_vectors_ = nullptr;
    }
    if (d_sdf_grid_) {
        cudaFree(d_sdf_grid_);
        d_sdf_grid_ = nullptr;
    }
    if (d_filter_b_) {
        cudaFree(d_filter_b_);
        d_filter_b_ = nullptr;
    }
    if (d_filter_a_) {
        cudaFree(d_filter_a_);
        d_filter_a_ = nullptr;
    }
    if (d_filter_state_x_) {
        cudaFree(d_filter_state_x_);
        d_filter_state_x_ = nullptr;
    }
    if (d_filter_state_y_) {
        cudaFree(d_filter_state_y_);
        d_filter_state_y_ = nullptr;
    }
    if (d_boundary_vn_) {
        cudaFree(d_boundary_vn_);
        d_boundary_vn_ = nullptr;
    }
    if (d_boundary_pressure_) {
        cudaFree(d_boundary_pressure_);
        d_boundary_pressure_ = nullptr;
    }
    num_boundary_nodes_ = 0;
}

void FDTDSolver::set_boundary_conditions(
    const uint8_t* boundary_mask,
    const uint8_t* water_mask,
    const float* normal_vectors,
    const float* sdf_grid,
    const float* filter_b,
    const float* filter_a,
    int filter_order,
    bool use_dif,
    bool use_ibm,
    bool use_rigid
) {
    // 入力検証
    if (boundary_mask == nullptr) {
        throw std::invalid_argument("boundary_mask cannot be nullptr");
    }

    if (use_rigid && (use_dif || use_ibm)) {
        throw std::invalid_argument("use_rigid cannot be combined with use_dif/use_ibm");
    }
    
    // DIFを使用する場合の検証
    if (use_dif) {
        if (normal_vectors == nullptr) {
            throw std::invalid_argument("normal_vectors cannot be nullptr when use_dif is true");
        }
        if (filter_b == nullptr || filter_a == nullptr) {
            throw std::invalid_argument("filter_b and filter_a cannot be nullptr when use_dif is true");
        }
        if (filter_order < 1) {
            throw std::invalid_argument("filter_order must be >= 1 when use_dif is true");
        }
    }
    
    // IBMを使用する場合の検証
    if (use_ibm) {
        if (sdf_grid == nullptr) {
            throw std::invalid_argument("sdf_grid cannot be nullptr when use_ibm is true");
        }
        if (normal_vectors == nullptr) {
            throw std::invalid_argument("normal_vectors cannot be nullptr when use_ibm is true");
        }
    }
    
    // 既存の境界条件メモリを解放
    free_boundary_memory();
    
    use_dif_ = use_dif;
    use_ibm_ = use_ibm;
    use_rigid_ = use_rigid;
    filter_order_ = filter_order;
    boundary_conditions_set_ = false;
    
    size_t grid_size = nx_ * ny_ * nz_;

    bool has_water_mask = false;
    bool overlap = false;
    num_boundary_nodes_ = 0;
    if (water_mask != nullptr) {
        for (size_t i = 0; i < grid_size; ++i) {
            bool ceramic = boundary_mask[i] != 0;
            bool water = water_mask[i] != 0;
            if (ceramic && water) {
                overlap = true;
                break;
            }
            if (ceramic) {
                num_boundary_nodes_++;
            }
            if (water) {
                has_water_mask = true;
            }
        }
    } else {
        for (size_t i = 0; i < grid_size; ++i) {
            if (boundary_mask[i] != 0) {
                num_boundary_nodes_++;
            }
        }
    }

    if (overlap) {
        throw std::invalid_argument("boundary_mask and water_mask must not overlap");
    }

    // Ceramic boundary mask
    size_t mask_size = grid_size * sizeof(uint8_t);
    CUDA_CHECK(cudaMalloc(&d_boundary_mask_, mask_size));
    CUDA_CHECK(cudaMemcpy(d_boundary_mask_, boundary_mask, mask_size, cudaMemcpyHostToDevice));

    // Water boundary mask (rigid/Neumann)
    if (has_water_mask) {
        CUDA_CHECK(cudaMalloc(&d_boundary_mask_water_, mask_size));
        CUDA_CHECK(cudaMemcpy(d_boundary_mask_water_, water_mask, mask_size, cudaMemcpyHostToDevice));
    }
    
    // 法線ベクトルのコピー（指定されている場合）
    if (normal_vectors != nullptr) {
        size_t normal_size = grid_size * 3 * sizeof(float);
        CUDA_CHECK(cudaMalloc(&d_normal_vectors_, normal_size));
        CUDA_CHECK(cudaMemcpy(d_normal_vectors_, normal_vectors, normal_size, cudaMemcpyHostToDevice));
    }
    
    // SDFグリッドのコピー（IBMを使用する場合、推奨）
    if (use_ibm && sdf_grid != nullptr) {
        size_t sdf_size = grid_size * sizeof(float);
        CUDA_CHECK(cudaMalloc(&d_sdf_grid_, sdf_size));
        CUDA_CHECK(cudaMemcpy(d_sdf_grid_, sdf_grid, sdf_size, cudaMemcpyHostToDevice));
    }
    
    // フィルタ係数のコピー（DIFを使用する場合）
    if (use_dif && filter_b != nullptr && filter_a != nullptr && filter_order > 0) {
        size_t filter_size = (filter_order + 1) * sizeof(float);
        CUDA_CHECK(cudaMalloc(&d_filter_b_, filter_size));
        CUDA_CHECK(cudaMalloc(&d_filter_a_, filter_size));
        CUDA_CHECK(cudaMemcpy(d_filter_b_, filter_b, filter_size, cudaMemcpyHostToDevice));
        CUDA_CHECK(cudaMemcpy(d_filter_a_, filter_a, filter_size, cudaMemcpyHostToDevice));
        
        // IIRフィルタの状態変数バッファの割り当て
        // メモリレイアウト: d_filter_state_x_[grid_idx * filter_order + delay]
        // 簡素化のため、グリッド全体のサイズで割り当て（境界ノードでない場合も含む）
        size_t state_size = grid_size * filter_order * sizeof(float);
        if (state_size > 0) {
            CUDA_CHECK(cudaMalloc(&d_filter_state_x_, state_size));
            CUDA_CHECK(cudaMalloc(&d_filter_state_y_, state_size));
            // ゼロで初期化（静止状態から開始）
            CUDA_CHECK(cudaMemset(d_filter_state_x_, 0, state_size));
            CUDA_CHECK(cudaMemset(d_filter_state_y_, 0, state_size));
        }

        // Boundary normal velocity buffer (v_n).
        size_t vn_size = grid_size * sizeof(float);
        CUDA_CHECK(cudaMalloc(&d_boundary_vn_, vn_size));
        CUDA_CHECK(cudaMemset(d_boundary_vn_, 0, vn_size));

        size_t boundary_size = grid_size * sizeof(float);
        CUDA_CHECK(cudaMalloc(&d_boundary_pressure_, boundary_size));
        CUDA_CHECK(cudaMemset(d_boundary_pressure_, 0, boundary_size));
    }
    
    boundary_conditions_set_ = true;
}

void FDTDSolver::apply_boundary_conditions() {
    if (!boundary_conditions_set_ || d_boundary_mask_ == nullptr) {
        return;
    }
    
    // カーネル起動パラメータ
    dim3 block_size(8, 8, 4);
    dim3 grid_size(
        (nx_ + block_size.x - 1) / block_size.x,
        (ny_ + block_size.y - 1) / block_size.y,
        (nz_ + block_size.z - 1) / block_size.z
    );
    
    // DIFの適用（完全実装）
    if (use_dif_ && d_normal_vectors_ != nullptr && d_filter_b_ != nullptr &&
        d_filter_a_ != nullptr && d_boundary_vn_ != nullptr &&
        d_boundary_pressure_ != nullptr && filter_order_ > 0) {
        apply_boundary_conditions_kernel<<<grid_size, block_size>>>(
            d_p_current_,
            d_boundary_pressure_,
            d_boundary_mask_,
            d_normal_vectors_,  // 法線ベクトル
            d_filter_b_,
            d_filter_a_,
            filter_order_,
            d_filter_state_x_,  // 状態変数（入力履歴）
            d_filter_state_y_,  // 状態変数（出力履歴）
            d_boundary_vn_,
            dx_, dy_, dz_,      // グリッド間隔
            dt_, sound_speed_,
            nx_, ny_, nz_,
            use_dif_,
            use_ibm_
        );
        CUDA_CHECK(cudaGetLastError());

        apply_boundary_updates_kernel<<<grid_size, block_size>>>(
            d_p_current_,
            d_boundary_pressure_,
            d_boundary_mask_,
            nx_, ny_, nz_
        );
        CUDA_CHECK(cudaGetLastError());
    }

    // Rigid boundary (dp/dn = 0) for ceramic mask (legacy mode).
    if (use_rigid_) {
        apply_rigid_boundary_kernel<<<grid_size, block_size>>>(
            d_p_current_,
            d_boundary_mask_,
            d_normal_vectors_,
            nx_, ny_, nz_
        );
        CUDA_CHECK(cudaGetLastError());
    }

    // Water boundary (rigid/Neumann).
    if (d_boundary_mask_water_ != nullptr) {
        apply_rigid_boundary_kernel<<<grid_size, block_size>>>(
            d_p_current_,
            d_boundary_mask_water_,
            d_normal_vectors_,
            nx_, ny_, nz_
        );
        CUDA_CHECK(cudaGetLastError());
    }
    
    // IBMの適用（SDFと法線ベクトルを使用）
    if (use_ibm_ && d_sdf_grid_ != nullptr && d_normal_vectors_ != nullptr) {
        // apply_ibm_boundary_kernelを呼び出し
        // カーネルはcuda_boundary_conditions.cuで定義されている
        apply_ibm_boundary_kernel<<<grid_size, block_size>>>(
            d_p_current_,
            d_boundary_mask_,
            d_sdf_grid_,
            d_normal_vectors_,
            dx_, dy_, dz_,
            nx_, ny_, nz_
        );
        CUDA_CHECK(cudaGetLastError());
    }
    
    CUDA_CHECK(cudaDeviceSynchronize());
}

