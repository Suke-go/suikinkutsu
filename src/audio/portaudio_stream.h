#ifndef PORTAUDIO_STREAM_H
#define PORTAUDIO_STREAM_H

#include <portaudio.h>
#include <cuda_runtime.h>
#include <vector>
#include <atomic>
#include <mutex>
#include <memory>
#include <cstddef>

/**
 * @brief AudioStream: PortAudioを使用したリアルタイムオーディオ出力クラス
 * 
 * CUDAデバイスメモリ上の圧力場データをリアルタイムで収音し、
 * PortAudio経由でオーディオ出力します。
 */
class AudioStream {
public:
    /**
     * コンストラクタ
     * 
     * @param sample_rate: サンプリングレート [Hz] (デフォルト: 48000)
     * @param frames_per_buffer: バッファサイズ（フレーム数）(デフォルト: 256)
     */
    AudioStream(int sample_rate = 48000, int frames_per_buffer = 256);
    
    /**
     * デストラクタ
     */
    ~AudioStream();
    
    /**
     * ストリームの開始
     * 
     * @return 成功した場合true、失敗した場合false
     */
    bool start();
    
    /**
     * ストリームの停止
     */
    void stop();
    
    /**
     * ストリームがアクティブかどうか
     * 
     * @return アクティブな場合true
     */
    bool is_active() const;
    
    /**
     * リスナー位置の設定
     * 
     * @param x, y, z: リスナー位置（グリッド座標）
     */
    void set_listener_position(int x, int y, int z);
    
    /**
     * 圧力場データの登録
     * 
     * CUDAメモリ上の圧力場を参照します。このメソッドは
     * FDTDソルバーのupdate()後に呼び出されることを想定しています。
     * 
     * @param d_pressure: 圧力場のデバイスメモリポインタ（CUDA）
     * @param nx, ny, nz: グリッドサイズ
     */
    void register_pressure_field(float* d_pressure, int nx, int ny, int nz);

    /**
     * Register a handle that tracks the current pressure pointer (swap-safe).
     *
     * @param pressure_ptr_handle: Address of a std::atomic<float*> holding current device pointer
     * @param nx, ny, nz: Grid size
     */
    void register_pressure_field_ptr_handle(size_t pressure_ptr_handle, int nx, int ny, int nz);

    /**
     * Enqueue a single pressure sample (host value).
     */
    bool push_pressure_sample(float pressure_value);

    /**
     * Enqueue multiple pressure samples (host values).
     */
    size_t push_pressure_samples(const std::vector<float>& pressure_values);

    /**
     * Copy the current listener pressure from device and enqueue it.
     */
    bool capture_listener_sample();
    
    /**
     * PortAudio callback (audio thread).
     *
     * This callback only consumes samples from the ring buffer.
     * Use push_pressure_sample() or capture_listener_sample() elsewhere.
     */
    static int audio_callback(const void* input_buffer,
                             void* output_buffer,
                             unsigned long frames_per_buffer,
                             const PaStreamCallbackTimeInfo* time_info,
                             PaStreamCallbackFlags status_flags,
                             void* user_data);
    
private:
    PaStream* stream_;                    // PortAudioストリーム
    int sample_rate_;                     // サンプリングレート [Hz]
    int frames_per_buffer_;               // バッファサイズ（フレーム数）
    std::atomic<bool> active_;            // ストリームのアクティブ状態
    
    // リスナー位置
    int listener_x_, listener_y_, listener_z_;
    
    // 圧力場への参照（CUDAメモリ）
    float* d_pressure_;
    std::atomic<float*>* d_pressure_ptr_handle_;
    int nx_, ny_, nz_;
    
    // スレッドセーフなアクセス制御
    mutable std::mutex mutex_;
    
    // リングバッファ（レイテンシー削減のため）
    std::vector<float> ring_buffer_;
    size_t ring_buffer_size_;
    std::atomic<size_t> ring_buffer_write_pos_;
    std::atomic<size_t> ring_buffer_read_pos_;
    
    // ホストメモリバッファ（CUDAメモリからの一時コピー用）
    std::vector<float> host_pressure_buffer_;

    // CUDAストリーム（非同期転送用）
    mutable cudaStream_t cuda_stream_;

    // Output gain applied in the audio callback.
    float output_gain_;
    
    /**
     * PortAudioの初期化
     */
    bool initialize_portaudio();
    
    /**
     * PortAudioの終了処理
     */
    void terminate_portaudio();
};

#endif // PORTAUDIO_STREAM_H

