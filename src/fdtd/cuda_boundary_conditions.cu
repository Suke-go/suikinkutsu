/**
 * Task 3.3: 境界条件カーネル（DIF + IBM）
 * 
 * DIF（デジタル・インピーダンス・フィルタ）と簡易IBM（埋め込み境界法）を実装します。
 */

#include "fdtd_solver.h"
#include <cuda_runtime.h>
#include <vector>
#include <cmath>
#include <stdexcept>
#include <string>

// CUDAのfloat3型を使用（vector_types.hに含まれる）
#include <vector_types.h>

// CUDAエラーチェックマクロ
#define CUDA_CHECK(call) \
    do { \
        cudaError_t err = call; \
        if (err != cudaSuccess) { \
            throw std::runtime_error("CUDA error: " + std::string(cudaGetErrorString(err))); \
        } \
    } while(0)

namespace {
    constexpr float kAirDensity = 1.204f;  // kg/m^3
    constexpr float kPassiveMaxReflection = 0.999f;
    constexpr float kPassiveMinIncident = 1e-12f;
}

__device__ __forceinline__ float clamp_passive_reflection(float p_incident, float p_reflected) {
    if (!isfinite(p_incident) || !isfinite(p_reflected)) {
        return 0.0f;
    }
    float abs_inc = fabsf(p_incident);
    if (abs_inc < kPassiveMinIncident) {
        return 0.0f;
    }
    float max_ref = abs_inc * kPassiveMaxReflection;
    if (fabsf(p_reflected) > max_ref) {
        p_reflected = copysignf(max_ref, p_reflected);
    }
    return p_reflected;
}

__device__ __forceinline__ float one_sided_grad_component(
    const float* __restrict__ p_current,
    int i, int j, int k,
    int nx, int ny, int nz,
    int di, int dj, int dk,
    float spacing
) {
    int ni = i + di;
    int nj = j + dj;
    int nk = k + dk;
    if (ni < 0 || ni >= nx || nj < 0 || nj >= ny || nk < 0 || nk >= nz) {
        return 0.0f;
    }
    int idx = i + j * nx + k * nx * ny;
    int nidx = ni + nj * nx + nk * nx * ny;
    int step = (di != 0) ? di : ((dj != 0) ? dj : dk);
    if (step == 0) {
        return 0.0f;
    }
    return (p_current[nidx] - p_current[idx]) / (spacing * static_cast<float>(step));
}

/**
 * DIF（デジタル・インピーダンス・フィルタ）の適用
 * @param p_current: 現在の圧力場
 * @param boundary_mask: 境界マスク（1が境界ノード）
 * @param normal_vectors: 法線ベクトル（nx*ny*nz*3）
 * @param filter_b: IIRフィルタの分子係数
 * @param filter_a: IIRフィルタの分母係数
 * @param filter_order: フィルタ次数
 * @param filter_state_x: 過去の入力履歴（各境界ノード × filter_order）
 * @param filter_state_y: 過去の出力履歴（各境界ノード × filter_order）
 * @param dx, dy, dz: グリッド間隔 [m]
 * @param nx, ny, nz: グリッドサイズ
 */
__global__ void apply_dif_boundary_kernel(
    float* __restrict__ p_current,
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
    int nx, int ny, int nz
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;
    
    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }
    
    int idx = i + j * nx + k * nx * ny;
    
    // 境界ノードでない場合はスキップ
    if (!boundary_mask[idx]) {
        return;
    }
    
    // 法線ベクトルを取得
    float3 normal = make_float3(
        normal_vectors[idx * 3 + 0],
        normal_vectors[idx * 3 + 1],
        normal_vectors[idx * 3 + 2]
    );
    
    // 法線ベクトルが無効な場合（長さがほぼ0）、スキップ
    float normal_len = sqrtf(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
    if (normal_len < 1e-6f) {
        return;
    }
    
    // 法線ベクトルを正規化
    normal.x /= normal_len;
    normal.y /= normal_len;
    normal.z /= normal_len;
    
        // One-sided gradient toward interior to reduce boundary feedback.
        int step_x = (normal.x >= 0.0f) ? -1 : 1;
        int step_y = (normal.y >= 0.0f) ? -1 : 1;
        int step_z = (normal.z >= 0.0f) ? -1 : 1;
        float grad_x = one_sided_grad_component(p_current, i, j, k, nx, ny, nz, step_x, 0, 0, dx);
        float grad_y = one_sided_grad_component(p_current, i, j, k, nx, ny, nz, 0, step_y, 0, dy);
        float grad_z = one_sided_grad_component(p_current, i, j, k, nx, ny, nz, 0, 0, step_z, dz);

        float grad_n = grad_x * normal.x + grad_y * normal.y + grad_z * normal.z;
    float vn = boundary_vn[idx];
    vn -= (dt / kAirDensity) * grad_n;
    float rho_c = kAirDensity * sound_speed;
    float p_incident = 0.5f * (p_current[idx] + rho_c * vn);
    if (!isfinite(p_incident)) {
        p_incident = 0.0f;
    }
    
    // 状態変数へのアクセス（グリッドインデックスを使用）
    int state_base = idx * filter_order;
    
    // IIRフィルタの差分方程式を適用
    // y[n] = b[0]*x[n] + b[1]*x[n-1] + ... + b[M]*x[n-M]
    //       - a[1]*y[n-1] - a[2]*y[n-2] - ... - a[N]*y[n-N]
    // 注: a[0] = 1.0 と仮定
    float output = filter_b[0] * p_incident;
    
    for (int delay = 1; delay <= filter_order; delay++) {
        int state_idx = state_base + (delay - 1);
        if (delay < filter_order + 1 && filter_b[delay] != 0.0f) {
            output += filter_b[delay] * filter_state_x[state_idx];
        }
        if (delay < filter_order + 1 && filter_a[delay] != 0.0f) {
            output -= filter_a[delay] * filter_state_y[state_idx];
        }
    }
    
    // 状態変数の更新（シフト）
    // 最も古い値を破棄し、新しい値を先頭に追加
    // filter_state_x[state_base + 0] が最新、filter_state_x[state_base + filter_order - 1] が最古
    if (filter_order > 1) {
        for (int delay = filter_order - 1; delay > 0; delay--) {
            int state_idx_old = state_base + (delay - 1);
            int state_idx_new = state_base + delay;
            // 範囲チェック（安全のため）
            if (state_idx_new < (nx * ny * nz * filter_order)) {
                filter_state_x[state_idx_new] = filter_state_x[state_idx_old];
                filter_state_y[state_idx_new] = filter_state_y[state_idx_old];
            }
        }
    }
    if (!isfinite(output)) {
        output = 0.0f;
    }
    float p_reflected = clamp_passive_reflection(p_incident, output);

    filter_state_x[state_base] = p_incident;
    filter_state_y[state_base] = p_reflected;
    
    // 境界での圧力を更新
    // 入射波と反射波を分離して処理
    // 簡易的な実装: 反射波成分を圧力場に加算
    // より正確な実装では、入射波と反射波を分離する必要がある
    // p_incident computed above.
    p_current[idx] = p_incident + p_reflected;
    boundary_vn[idx] = (p_incident - p_reflected) / rho_c;
}

/**
 * Rigid boundary (dp/dn = 0) kernel.
 *
 * Copies pressure from the nearest non-boundary neighbor along the dominant
 * normal direction; falls back to a 6-neighbor average when normals are absent.
 */
__global__ void apply_rigid_boundary_kernel(
    float* __restrict__ p_current,
    const uint8_t* __restrict__ boundary_mask,
    const float* __restrict__ normal_vectors,
    int nx, int ny, int nz
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;

    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }

    int idx = i + j * nx + k * nx * ny;

    if (!boundary_mask[idx]) {
        return;
    }

    if (normal_vectors != nullptr) {
        float3 normal = make_float3(
            normal_vectors[idx * 3 + 0],
            normal_vectors[idx * 3 + 1],
            normal_vectors[idx * 3 + 2]
        );
        float normal_len = sqrtf(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
        if (normal_len >= 1e-6f) {
            normal.x /= normal_len;
            normal.y /= normal_len;
            normal.z /= normal_len;

            float ax = fabsf(normal.x);
            float ay = fabsf(normal.y);
            float az = fabsf(normal.z);
            int step_x = 0;
            int step_y = 0;
            int step_z = 0;
            if (ax >= ay && ax >= az) {
                step_x = (normal.x >= 0.0f) ? 1 : -1;
            } else if (ay >= ax && ay >= az) {
                step_y = (normal.y >= 0.0f) ? 1 : -1;
            } else {
                step_z = (normal.z >= 0.0f) ? 1 : -1;
            }

            int ni = i + step_x;
            int nj = j + step_y;
            int nk = k + step_z;
            if (ni >= 0 && ni < nx && nj >= 0 && nj < ny && nk >= 0 && nk < nz) {
                int nidx = ni + nj * nx + nk * nx * ny;
                if (!boundary_mask[nidx]) {
                    p_current[idx] = p_current[nidx];
                    return;
                }
            }
        }
    }

    // Fallback: average of non-boundary neighbors.
    float sum = 0.0f;
    int count = 0;
    int nidx = (i + 1) + j * nx + k * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }
    nidx = (i - 1) + j * nx + k * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }
    nidx = i + (j + 1) * nx + k * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }
    nidx = i + (j - 1) * nx + k * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }
    nidx = i + j * nx + (k + 1) * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }
    nidx = i + j * nx + (k - 1) * nx * ny;
    if (!boundary_mask[nidx]) {
        sum += p_current[nidx];
        count++;
    }

    if (count > 0) {
        p_current[idx] = sum / static_cast<float>(count);
    }
}

/**
 * IBM（埋め込み境界法）の適用（完全実装）
 * 
 * SDFと法線ベクトルを使用した距離ベースの重み付け補間を実装します。
 * 
 * @param p_current: 現在の圧力場
 * @param boundary_mask: 境界マスク
 * @param sdf_grid: SDFグリッド（符号付き距離場）
 * @param normal_vectors: 法線ベクトル（nx*ny*nz*3）
 * @param dx, dy, dz: グリッド間隔 [m]
 * @param nx, ny, nz: グリッドサイズ
 */


__global__ void apply_ibm_boundary_kernel(
    float* __restrict__ p_current,
    const uint8_t* __restrict__ boundary_mask,
    const float* __restrict__ sdf_grid,
    const float* __restrict__ normal_vectors,
    float dx, float dy, float dz,
    int nx, int ny, int nz
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;
    
    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }
    
    int idx = i + j * nx + k * nx * ny;
    
    // 境界ノードでない場合はスキップ
    if (!boundary_mask[idx]) {
        return;
    }
    
    // SDF値と法線ベクトルを取得
    float phi = sdf_grid[idx];
    float3 normal = make_float3(
        normal_vectors[idx * 3 + 0],
        normal_vectors[idx * 3 + 1],
        normal_vectors[idx * 3 + 2]
    );
    
    // 法線ベクトルが無効な場合（長さがほぼ0）、簡易版にフォールバック
    float normal_len = sqrtf(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
    if (normal_len < 1e-6f) {
        // 簡易版: 6近傍の平均
        float sum = 0.0f;
        int count = 0;
        
        if (i + 1 < nx && !boundary_mask[(i+1) + j * nx + k * nx * ny]) {
            sum += p_current[(i+1) + j * nx + k * nx * ny];
            count++;
        }
        if (i - 1 >= 0 && !boundary_mask[(i-1) + j * nx + k * nx * ny]) {
            sum += p_current[(i-1) + j * nx + k * nx * ny];
            count++;
        }
        if (j + 1 < ny && !boundary_mask[i + (j+1) * nx + k * nx * ny]) {
            sum += p_current[i + (j+1) * nx + k * nx * ny];
            count++;
        }
        if (j - 1 >= 0 && !boundary_mask[i + (j-1) * nx + k * nx * ny]) {
            sum += p_current[i + (j-1) * nx + k * nx * ny];
            count++;
        }
        if (k + 1 < nz && !boundary_mask[i + j * nx + (k+1) * nx * ny]) {
            sum += p_current[i + j * nx + (k+1) * nx * ny];
            count++;
        }
        if (k - 1 >= 0 && !boundary_mask[i + j * nx + (k-1) * nx * ny]) {
            sum += p_current[i + j * nx + (k-1) * nx * ny];
            count++;
        }
        
        if (count > 0) {
            p_current[idx] = sum / count;
        }
        return;
    }
    
    // 法線ベクトルを正規化
    normal.x /= normal_len;
    normal.y /= normal_len;
    normal.z /= normal_len;
    
    // SDF値の絶対値（壁からの距離）
    float abs_phi = fabsf(phi);
    
    // 法線方向の反対側に補間点を探索
    // 内部（φ < 0）の場合は外部（正の方向）を、外部（φ > 0）の場合は内部（負の方向）を見る
    float search_dir = (phi < 0.0f) ? 1.0f : -1.0f;
    
    // 補間位置を計算: 境界ノード位置 + normal * |φ|
    // グリッド座標での距離
    float dist_x = search_dir * normal.x * abs_phi / dx;
    float dist_y = search_dir * normal.y * abs_phi / dy;
    float dist_z = search_dir * normal.z * abs_phi / dz;
    
    // 補間位置（グリッド座標）
    float interp_x = static_cast<float>(i) + dist_x;
    float interp_y = static_cast<float>(j) + dist_y;
    float interp_z = static_cast<float>(k) + dist_z;
    
    // 補間位置の前後のグリッド点を特定
    int i0 = static_cast<int>(floorf(interp_x));
    int i1 = i0 + 1;
    int j0 = static_cast<int>(floorf(interp_y));
    int j1 = j0 + 1;
    int k0 = static_cast<int>(floorf(interp_z));
    int k1 = k0 + 1;
    
    // 重みを計算（線形補間）
    float wx = interp_x - static_cast<float>(i0);
    float wy = interp_y - static_cast<float>(j0);
    float wz = interp_z - static_cast<float>(k0);
    
    // 境界チェックと補間値の計算
    float interp_value = 0.0f;
    float total_weight = 0.0f;
    
    // 8点のトライリニア補間
    int corners[8][3] = {
        {i0, j0, k0}, {i1, j0, k0}, {i0, j1, k0}, {i1, j1, k0},
        {i0, j0, k1}, {i1, j0, k1}, {i0, j1, k1}, {i1, j1, k1}
    };
    float weights[8] = {
        (1.0f - wx) * (1.0f - wy) * (1.0f - wz),
        wx * (1.0f - wy) * (1.0f - wz),
        (1.0f - wx) * wy * (1.0f - wz),
        wx * wy * (1.0f - wz),
        (1.0f - wx) * (1.0f - wy) * wz,
        wx * (1.0f - wy) * wz,
        (1.0f - wx) * wy * wz,
        wx * wy * wz
    };
    
    for (int c = 0; c < 8; ++c) {
        int ci = corners[c][0];
        int cj = corners[c][1];
        int ck = corners[c][2];
        
        // 境界チェック
        if (ci >= 0 && ci < nx && cj >= 0 && cj < ny && ck >= 0 && ck < nz) {
            int cidx = ci + cj * nx + ck * nx * ny;
            
            // 境界ノードでない場合のみ使用
            if (!boundary_mask[cidx]) {
                interp_value += p_current[cidx] * weights[c];
                total_weight += weights[c];
            }
        }
    }
    
    // 重みで正規化（有効な点が存在する場合）
    if (total_weight > 1e-6f) {
        p_current[idx] = interp_value / total_weight;
    }
}

/**
 * 境界条件の統合適用
 * 
 * DIFとIBMを順番に適用します。
 * 
 * 注: IBMは別のカーネル（apply_ibm_boundary_kernel）で適用するため、
 * このカーネルではDIFのみを処理します。
 */
__global__ void apply_boundary_conditions_kernel(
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
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;
    
    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }
    
    int idx = i + j * nx + k * nx * ny;
    
    // 境界ノードでない場合はスキップ
    if (!boundary_mask[idx]) {
        return;
    }
    
    // DIFの適用（完全実装）
    if (use_dif && normal_vectors != nullptr && filter_b != nullptr && filter_a != nullptr && filter_order > 0) {
        // 法線ベクトルを取得
        float3 normal = make_float3(
            normal_vectors[idx * 3 + 0],
            normal_vectors[idx * 3 + 1],
            normal_vectors[idx * 3 + 2]
        );
        
        // 法線ベクトルが無効な場合（長さがほぼ0）、スキップ
        float normal_len = sqrtf(normal.x * normal.x + normal.y * normal.y + normal.z * normal.z);
        if (normal_len < 1e-6f) {
            return;
        }
        
        // 法線ベクトルを正規化
        normal.x /= normal_len;
        normal.y /= normal_len;
        normal.z /= normal_len;
        
        // One-sided gradient toward interior to reduce boundary feedback.
        int step_x = (normal.x >= 0.0f) ? -1 : 1;
        int step_y = (normal.y >= 0.0f) ? -1 : 1;
        int step_z = (normal.z >= 0.0f) ? -1 : 1;
        float grad_x = one_sided_grad_component(p_input, i, j, k, nx, ny, nz, step_x, 0, 0, dx);
        float grad_y = one_sided_grad_component(p_input, i, j, k, nx, ny, nz, 0, step_y, 0, dy);
        float grad_z = one_sided_grad_component(p_input, i, j, k, nx, ny, nz, 0, 0, step_z, dz);

        float grad_n = grad_x * normal.x + grad_y * normal.y + grad_z * normal.z;
        float vn = boundary_vn[idx];
        vn -= (dt / kAirDensity) * grad_n;
        float rho_c = kAirDensity * sound_speed;
        float p_incident = 0.5f * (p_input[idx] + rho_c * vn);
        if (!isfinite(p_incident)) {
            p_incident = 0.0f;
        }
        
        // 状態変数へのアクセス（グリッドインデックスを使用）
        int state_base = idx * filter_order;
        
        // IIRフィルタの差分方程式を適用
        // y[n] = b[0]*x[n] + b[1]*x[n-1] + ... + b[M]*x[n-M]
        //       - a[1]*y[n-1] - a[2]*y[n-2] - ... - a[N]*y[n-N]
        // 注: a[0] = 1.0 と仮定
        float output = filter_b[0] * p_incident;
        
        for (int delay = 1; delay <= filter_order; delay++) {
            int state_idx = state_base + (delay - 1);
            if (delay < filter_order + 1 && filter_b[delay] != 0.0f) {
                output += filter_b[delay] * filter_state_x[state_idx];
            }
            if (delay < filter_order + 1 && filter_a[delay] != 0.0f) {
                output -= filter_a[delay] * filter_state_y[state_idx];
            }
        }
        
        // 状態変数の更新（シフト）
        // 最も古い値を破棄し、新しい値を先頭に追加
        if (filter_order > 1) {
            for (int delay = filter_order - 1; delay > 0; delay--) {
                int state_idx_old = state_base + (delay - 1);
                int state_idx_new = state_base + delay;
                // 範囲チェック（安全のため）
                if (state_idx_new < (nx * ny * nz * filter_order)) {
                    filter_state_x[state_idx_new] = filter_state_x[state_idx_old];
                    filter_state_y[state_idx_new] = filter_state_y[state_idx_old];
                }
            }
        }
        if (!isfinite(output)) {
            output = 0.0f;
        }
        float p_reflected = clamp_passive_reflection(p_incident, output);

        filter_state_x[state_base] = p_incident;
        filter_state_y[state_base] = p_reflected;
        
        // 境界での圧力を更新
        // 入射波と反射波を分離して処理
        // p_incident computed above.
        p_output[idx] = p_incident + p_reflected;
        boundary_vn[idx] = (p_incident - p_reflected) / rho_c;
    }
    
    // 注: IBMは別のカーネルで適用するため、ここでは処理しない
}

__global__ void apply_boundary_updates_kernel(
    float* __restrict__ p_current,
    const float* __restrict__ p_boundary,
    const uint8_t* __restrict__ boundary_mask,
    int nx, int ny, int nz
) {
    int i = blockIdx.x * blockDim.x + threadIdx.x;
    int j = blockIdx.y * blockDim.y + threadIdx.y;
    int k = blockIdx.z * blockDim.z + threadIdx.z;

    if (i < 1 || i >= nx - 1 || j < 1 || j >= ny - 1 || k < 1 || k >= nz - 1) {
        return;
    }

    int idx = i + j * nx + k * nx * ny;

    if (!boundary_mask[idx]) {
        return;
    }

    p_current[idx] = p_boundary[idx];
}

// FDTDSolverクラスに境界条件処理を追加するための拡張
// 注: 実際の実装では、FDTDSolverクラスにメソッドを追加する必要がある
// ここでは、スタンドアロンの関数として実装

// 注: apply_boundary_conditions()関数は削除しました
// FDTDSolverクラスのset_boundary_conditions()とapply_boundary_conditions()メソッドを使用してください

