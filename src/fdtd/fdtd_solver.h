#ifndef FDTD_SOLVER_H
#define FDTD_SOLVER_H

#include <cuda_runtime.h>
#include <atomic>
#include <cstdint>
#include <cstddef>
#include <vector>

/**
 * FDTDソルバーのメインクラス
 * 
 * 27点IWBスキームによる音響伝搬シミュレーションを管理します。
 */
class FDTDSolver {
public:
    /**
     * コンストラクタ
     * 
     * @param nx, ny, nz: グリッドサイズ
     * @param dx, dy, dz: グリッド間隔 [m]
     * @param dt: タイムステップ [s]
     * @param sound_speed: 音速 [m/s]
     */
    FDTDSolver(int nx, int ny, int nz, 
               float dx, float dy, float dz,
               float dt, float sound_speed);
    
    /**
     * デストラクタ
     */
    ~FDTDSolver();
    
    /**
     * 圧力場の更新（1タイムステップ）
     *
     * @param apply_boundary Apply boundary conditions after the update.
     */
    void update(bool apply_boundary = true);
    
    /**
     * ソフトソースの注入（点ソース）
     * 
     * @param x, y, z: ソース位置（グリッド座標）
     * @param value: 注入する値
     */
    void inject_source(int x, int y, int z, float value);
    
    /**
     * ソフトソースの注入（ガウス分布）
     * 
     * @param x, y, z: ソース中心位置（グリッド座標）
     * @param value: 注入する値（中心での値）
     * @param sigma: ガウス分布の標準偏差（グリッド単位、デフォルト: 1.0）
     */
    void inject_source_gaussian(int x, int y, int z, float value, float sigma = 1.0f);
    
    /**
     * ソフトソース注入（単一音源、時系列データ）
     * 
     * @param x, y, z: ソース位置（グリッド座標）
     * @param waveform: 時系列データ（ホストメモリ）
     * @param num_samples: 波形のサンプル数
     * @param current_sample_index: 現在のサンプルインデックス
     */
    void inject_soft_source_time_series(
        int x, int y, int z,
        const float* waveform,
        int num_samples,
        int current_sample_index
    );
    
    /**
     * ソフトソース注入（複数音源）
     * 
     * @param source_x: 音源X座標の配列
     * @param source_y: 音源Y座標の配列
     * @param source_z: 音源Z座標の配列
     * @param source_values: 注入する値の配列
     */
    void inject_multiple_soft_sources(
        const std::vector<int>& source_x,
        const std::vector<int>& source_y,
        const std::vector<int>& source_z,
        const std::vector<float>& source_values
    );
    
    /**
     * リスナー位置での圧力値を取得
     * 
     * @param x, y, z: リスナー位置（グリッド座標）
     * @param value: 出力: 圧力値
     */
    void get_pressure_at_position(int x, int y, int z, float& value);

    /**
     * Get pressure values at multiple listener positions (grid coordinates).
     *
     * listener_positions is a flat array [x0, y0, z0, x1, y1, z1, ...].
     * output will be resized to num_listeners.
     */
    void get_pressure_at_positions(
        const std::vector<int>& listener_positions,
        std::vector<float>& output
    );

    /**
     * Get pressure values at positions expressed in world coordinates.
     *
     * positions_xyz is [x, y, z, ...] in units consistent with dx/dy/dz.
     * origin defines the world position of grid index (0,0,0).
     */
    void get_pressure_at_positions_world(
        const std::vector<float>& positions_xyz,
        std::vector<float>& output,
        float origin_x = 0.0f,
        float origin_y = 0.0f,
        float origin_z = 0.0f
    );
    
    /**
     * 圧力場の取得（ホストメモリにコピー）
     * 
     * @param output: 出力配列（nx * ny * nz要素）
     */
    void get_pressure(float* output);
    
    /**
     * 圧力場の設定（デバイスメモリにコピー）
     * 
     * @param input: 入力配列（nx * ny * nz要素）
     */
    void set_pressure(const float* input);
    
    /**
     * グリッドサイズの取得
     */
    void get_grid_size(int& nx, int& ny, int& nz) const {
        nx = nx_;
        ny = ny_;
        nz = nz_;
    }

    /**
     * Grid spacing (dx, dy, dz).
     */
    void get_grid_spacing(float& dx, float& dy, float& dz) const {
        dx = dx_;
        dy = dy_;
        dz = dz_;
    }

    /**
     * Time step dt.
     */
    float get_time_step() const { return dt_; }

    /**
     * Sound speed.
     */
    float get_sound_speed() const { return sound_speed_; }

    /**
     * Effective sound speed after stability clamp.
     */
    float get_effective_sound_speed() const;

    /**
     * Set/get global damping coefficient sigma [1/s] for air loss.
     * sigma >= 0.0; larger values damp more strongly.
     */
    void set_global_damping(float damping);
    float get_global_damping() const { return damping_; }

    /**
     * Set/get sound diffusivity b [m^2/s] for frequency-dependent damping.
     */
    void set_sound_diffusivity(float diffusivity);
    float get_sound_diffusivity() const { return diffusivity_; }
    
    /**
     * 境界条件の設定
     * 
     * @param boundary_mask: 境界マスク（ホストメモリ、nx*ny*nz要素、0/1）
     * @param water_mask: Water boundary mask (rigid/Neumann, optional, 0/1).
     * @param normal_vectors: 法線ベクトル（ホストメモリ、nx*ny*nz*3要素、NULL可）
     * @param sdf_grid: SDFグリッド（ホストメモリ、nx*ny*nz要素、NULL可）
     * @param filter_b: IIRフィルタの分子係数（NULL可）
     * @param filter_a: IIRフィルタの分母係数（NULL可）
     * @param filter_order: フィルタ次数（filter_b/aがNULLでない場合）
     * @param use_dif: DIFを使用するか
     * @param use_ibm: IBMを使用するか
     * @param use_rigid: Rigid boundary (dp/dn = 0) for ceramic mask.
     */
    void set_boundary_conditions(
        const uint8_t* boundary_mask,
        const uint8_t* water_mask = nullptr,
        const float* normal_vectors = nullptr,
        const float* sdf_grid = nullptr,
        const float* filter_b = nullptr,
        const float* filter_a = nullptr,
        int filter_order = 0,
        bool use_dif = false,
        bool use_ibm = false,
        bool use_rigid = false
    );
    
    /**
     * 境界条件の適用（update()の後に呼び出し）
     */
    void apply_boundary_conditions();
    
    /**
     * 現在の圧力場ポインタを取得（内部使用）
     */
    float* get_current_pressure_ptr() const { return d_p_current_; }

    /**
     * Return a handle that tracks the current pressure pointer (audio integration).
     */
    size_t get_current_pressure_ptr_handle() const {
        return reinterpret_cast<size_t>(&current_pressure_ptr_);
    }
    
private:
    int nx_, ny_, nz_;  // グリッドサイズ
    float dx_, dy_, dz_;  // グリッド間隔
    float dt_;  // タイムステップ
    float sound_speed_;  // 音速
    float lambda_sq_;  // λ² = (c*dt/dx)²
    float damping_;  // Global damping coefficient [1/s]
    float diffusivity_;  // Sound diffusivity [m^2/s] for frequency-dependent damping
    
    // CUDAデバイスメモリ
    float* d_p_old_;      // 前のタイムステップの圧力
    float* d_p_current_; // 現在のタイムステップの圧力
    float* d_p_new_;      // 次のタイムステップの圧力
    std::atomic<float*> current_pressure_ptr_;
    
    // Kowalczyk係数（27点IWBスキーム）
    float coeff_a_, coeff_b_, coeff_c_;
    
    // 境界条件関連
    uint8_t* d_boundary_mask_;  // Ceramic boundary mask (device, 0/1)
    uint8_t* d_boundary_mask_water_;  // Water boundary mask (device, 0/1)
    float* d_normal_vectors_;  // 法線ベクトル（デバイスメモリ、nx*ny*nz*3）
    float* d_sdf_grid_;  // SDFグリッド（デバイスメモリ、nx*ny*nz）
    float* d_filter_b_;  // IIRフィルタ分子係数（デバイスメモリ）
    float* d_filter_a_;  // IIRフィルタ分母係数（デバイスメモリ）
    float* d_boundary_vn_;  // 境界法線速度 v_n（デバイスメモリ、nx*ny*nz）
    float* d_boundary_pressure_;  // Boundary output buffer (nx*ny*nz)
    int filter_order_;  // フィルタ次数
    bool use_dif_;  // DIFを使用するか
    bool use_ibm_;  // IBMを使用するか
    bool use_rigid_;  // Rigid boundaryを使用するか
    bool boundary_conditions_set_;  // 境界条件が設定されているか
    
    // DIF用のIIRフィルタ状態変数（各境界ノードごと）
    float* d_filter_state_x_;  // 過去の入力履歴（各境界ノード × filter_order）
    float* d_filter_state_y_;  // 過去の出力履歴（各境界ノード × filter_order）
    int num_boundary_nodes_;  // 境界ノードの総数
    
    /**
     * CUDAメモリの割り当て
     */
    void allocate_memory();
    
    /**
     * CUDAメモリの解放
     */
    void free_memory();
    
    /**
     * 境界条件メモリの解放
     */
    void free_boundary_memory();
    
    /**
     * Kowalczyk係数の計算
     */
    void calculate_iwb_coefficients();
};

#endif // FDTD_SOLVER_H

