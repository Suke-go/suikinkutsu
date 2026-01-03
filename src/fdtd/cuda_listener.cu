/**
 * Task 4.2: リスナー位置での圧力値取得CUDAカーネル
 * 
 * リスナー位置での圧力値を効率的に取得するためのCUDAカーネル
 */

#include <cuda_runtime.h>

/**
 * リスナー位置での圧力値を取得するカーネル
 * 
 * @param pressure: 圧力場（デバイスメモリ、read-only）
 * @param listener_positions: リスナー位置の配列 [x, y, z, x, y, z, ...]（デバイスメモリ）
 * @param output: 出力配列（デバイスメモリ、各リスナー位置での圧力値）
 * @param num_listeners: リスナーの数
 * @param nx, ny, nz: グリッドサイズ
 */
__global__ void get_pressure_at_positions_kernel(
    const float* __restrict__ pressure,
    const int* __restrict__ listener_positions,
    float* __restrict__ output,
    int num_listeners,
    int nx, int ny, int nz
) {
    int idx = blockIdx.x * blockDim.x + threadIdx.x;
    
    if (idx < num_listeners) {
        // リスナー位置のインデックス（各リスナーは3つの値: x, y, z）
        int x = listener_positions[idx * 3 + 0];
        int y = listener_positions[idx * 3 + 1];
        int z = listener_positions[idx * 3 + 2];
        
        // 境界チェック
        if (x >= 0 && x < nx && y >= 0 && y < ny && z >= 0 && z < nz) {
            // 1次元インデックスの計算
            int linear_idx = x + y * nx + z * nx * ny;
            
            // 圧力値を取得
            output[idx] = pressure[linear_idx];
        } else {
            // 境界外の場合は0を返す
            output[idx] = 0.0f;
        }
    }
}

/**
 * リスナー位置での圧力値を補間して取得するカーネル（将来の拡張用）
 * 
 * 現在は実装していませんが、必要に応じてトライリニア補間を実装できます。
 */

