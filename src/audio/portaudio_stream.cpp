#include "portaudio_stream.h"
#include <cuda_runtime.h>
#include <algorithm>
#include <cstring>
#include <stdexcept>
#include <iostream>

// CUDAエラーチェックマクロ
#define CUDA_CHECK(call) \
    do { \
        cudaError_t err = call; \
        if (err != cudaSuccess) { \
            std::cerr << "CUDA error in AudioStream: " << cudaGetErrorString(err) << std::endl; \
        } \
    } while(0)

AudioStream::AudioStream(int sample_rate, int frames_per_buffer)
    : stream_(nullptr)
    , sample_rate_(sample_rate)
    , frames_per_buffer_(frames_per_buffer)
    , active_(false)
    , listener_x_(0)
    , listener_y_(0)
    , listener_z_(0)
    , d_pressure_(nullptr)
    , d_pressure_ptr_handle_(nullptr)
    , nx_(0)
    , ny_(0)
    , nz_(0)
    , ring_buffer_size_(static_cast<size_t>(std::max(sample_rate / 10, frames_per_buffer * 2)))  // 100ms分のバッファ
    , ring_buffer_write_pos_(0)
    , ring_buffer_read_pos_(0)
    , cuda_stream_(nullptr)
    , output_gain_(0.1f)
{
    if (ring_buffer_size_ < 2) {
        ring_buffer_size_ = 2;
    }
    ring_buffer_.resize(ring_buffer_size_, 0.0f);
    host_pressure_buffer_.clear();
    
    // CUDAストリームの作成（非同期転送用）
    CUDA_CHECK(cudaStreamCreate(&cuda_stream_));
    
    if (!initialize_portaudio()) {
        cudaStreamDestroy(cuda_stream_);
        throw std::runtime_error("Failed to initialize PortAudio");
    }
}

AudioStream::~AudioStream() {
    stop();
    terminate_portaudio();
    
    // CUDAストリームの破棄
    if (cuda_stream_ != nullptr) {
        CUDA_CHECK(cudaStreamDestroy(cuda_stream_));
        cuda_stream_ = nullptr;
    }
}

bool AudioStream::initialize_portaudio() {
    PaError err = Pa_Initialize();
    if (err != paNoError) {
        std::cerr << "PortAudio initialization error: " << Pa_GetErrorText(err) << std::endl;
        return false;
    }
    return true;
}

void AudioStream::terminate_portaudio() {
    PaError err = Pa_Terminate();
    if (err != paNoError) {
        std::cerr << "PortAudio termination error: " << Pa_GetErrorText(err) << std::endl;
    }
}

bool AudioStream::start() {
    if (stream_ != nullptr) {
        return false;  // 既に開始されている
    }
    
    if (d_pressure_ == nullptr && d_pressure_ptr_handle_ == nullptr) {
        std::cerr << "Pressure field not registered" << std::endl;
        return false;
    }
    
    // ストリームパラメータの設定
    PaStreamParameters output_parameters;
    output_parameters.device = Pa_GetDefaultOutputDevice();
    if (output_parameters.device == paNoDevice) {
        std::cerr << "No default output device found" << std::endl;
        return false;
    }
    
    const PaDeviceInfo* device_info = Pa_GetDeviceInfo(output_parameters.device);
    output_parameters.channelCount = 1;  // モノラル
    output_parameters.sampleFormat = paFloat32;
    output_parameters.suggestedLatency = device_info->defaultLowOutputLatency;
    output_parameters.hostApiSpecificStreamInfo = nullptr;
    
    // ストリームの開始
    PaError err = Pa_OpenStream(
        &stream_,
        nullptr,  // 入力なし
        &output_parameters,
        sample_rate_,
        frames_per_buffer_,
        paClipOff,  // クリッピングを許可
        audio_callback,
        this  // user_dataとしてthisを渡す
    );
    
    if (err != paNoError) {
        std::cerr << "PortAudio stream open error: " << Pa_GetErrorText(err) << std::endl;
        stream_ = nullptr;
        return false;
    }
    
    err = Pa_StartStream(stream_);
    if (err != paNoError) {
        std::cerr << "PortAudio stream start error: " << Pa_GetErrorText(err) << std::endl;
        Pa_CloseStream(stream_);
        stream_ = nullptr;
        return false;
    }
    
    active_ = true;
    return true;
}

void AudioStream::stop() {
    if (stream_ != nullptr) {
        active_ = false;
        PaError err = Pa_StopStream(stream_);
        if (err != paNoError) {
            std::cerr << "PortAudio stream stop error: " << Pa_GetErrorText(err) << std::endl;
        }
        err = Pa_CloseStream(stream_);
        if (err != paNoError) {
            std::cerr << "PortAudio stream close error: " << Pa_GetErrorText(err) << std::endl;
        }
        stream_ = nullptr;
    }
}

bool AudioStream::is_active() const {
    return active_ && stream_ != nullptr;
}

void AudioStream::set_listener_position(int x, int y, int z) {
    std::lock_guard<std::mutex> lock(mutex_);
    listener_x_ = x;
    listener_y_ = y;
    listener_z_ = z;
}

void AudioStream::register_pressure_field(float* d_pressure, int nx, int ny, int nz) {
    std::lock_guard<std::mutex> lock(mutex_);
    d_pressure_ = d_pressure;
    d_pressure_ptr_handle_ = nullptr;
    nx_ = nx;
    ny_ = ny;
    nz_ = nz;
    
    // ホストメモリバッファのサイズを調整（必要に応じて）
    size_t buffer_size = nx * ny * nz;
    if (host_pressure_buffer_.size() < buffer_size) {
        host_pressure_buffer_.resize(buffer_size);
    }
}

void AudioStream::register_pressure_field_ptr_handle(size_t pressure_ptr_handle, int nx, int ny, int nz) {
    std::lock_guard<std::mutex> lock(mutex_);
    if (pressure_ptr_handle == 0) {
        d_pressure_ptr_handle_ = nullptr;
    } else {
        d_pressure_ptr_handle_ = reinterpret_cast<std::atomic<float*>*>(pressure_ptr_handle);
    }
    d_pressure_ = nullptr;
    nx_ = nx;
    ny_ = ny;
    nz_ = nz;

    size_t buffer_size = nx * ny * nz;
    if (host_pressure_buffer_.size() < buffer_size) {
        host_pressure_buffer_.resize(buffer_size);
    }
}

bool AudioStream::push_pressure_sample(float pressure_value) {
    if (ring_buffer_size_ < 2) {
        return false;
    }

    size_t write_pos = ring_buffer_write_pos_.load(std::memory_order_relaxed);
    size_t next_pos = (write_pos + 1) % ring_buffer_size_;
    size_t read_pos = ring_buffer_read_pos_.load(std::memory_order_acquire);
    if (next_pos == read_pos) {
        return false;  // buffer full
    }

    ring_buffer_[write_pos] = pressure_value;
    ring_buffer_write_pos_.store(next_pos, std::memory_order_release);
    return true;
}

size_t AudioStream::push_pressure_samples(const std::vector<float>& pressure_values) {
    size_t written = 0;
    for (float sample : pressure_values) {
        if (!push_pressure_sample(sample)) {
            break;
        }
        ++written;
    }
    return written;
}

bool AudioStream::capture_listener_sample() {
    float* pressure_ptr = nullptr;
    int nx = 0;
    int ny = 0;
    int nz = 0;
    int lx = 0;
    int ly = 0;
    int lz = 0;

    {
        std::lock_guard<std::mutex> lock(mutex_);
        if (d_pressure_ptr_handle_ != nullptr) {
            pressure_ptr = d_pressure_ptr_handle_->load(std::memory_order_acquire);
        } else {
            pressure_ptr = d_pressure_;
        }
        nx = nx_;
        ny = ny_;
        nz = nz_;
        lx = listener_x_;
        ly = listener_y_;
        lz = listener_z_;
    }

    if (pressure_ptr == nullptr || nx <= 0 || ny <= 0 || nz <= 0) {
        return false;
    }

    int idx = lx + ly * nx + lz * nx * ny;
    if (idx < 0 || idx >= nx * ny * nz) {
        return false;
    }

    float pressure_value = 0.0f;
    CUDA_CHECK(cudaMemcpyAsync(
        &pressure_value,
        &pressure_ptr[idx],
        sizeof(float),
        cudaMemcpyDeviceToHost,
        cuda_stream_
    ));
    CUDA_CHECK(cudaStreamSynchronize(cuda_stream_));

    return push_pressure_sample(pressure_value);
}

int AudioStream::audio_callback(const void* input_buffer,
                                void* output_buffer,
                                unsigned long frames_per_buffer,
                                const PaStreamCallbackTimeInfo* time_info,
                                PaStreamCallbackFlags status_flags,
                                void* user_data) {
    AudioStream* stream = static_cast<AudioStream*>(user_data);
    
    if (!stream->active_) {
        // Output silence when inactive
        float* out = static_cast<float*>(output_buffer);
        std::fill(out, out + frames_per_buffer, 0.0f);
        return paContinue;
    }

    float* out = static_cast<float*>(output_buffer);

    if (stream->ring_buffer_size_ < 2) {
        std::fill(out, out + frames_per_buffer, 0.0f);
        return paContinue;
    }

    size_t read_pos = stream->ring_buffer_read_pos_.load(std::memory_order_relaxed);
    size_t write_pos = stream->ring_buffer_write_pos_.load(std::memory_order_acquire);

    for (unsigned long i = 0; i < frames_per_buffer; ++i) {
        if (read_pos == write_pos) {
            out[i] = 0.0f;
        } else {
            out[i] = stream->ring_buffer_[read_pos] * stream->output_gain_;
            read_pos = (read_pos + 1) % stream->ring_buffer_size_;
        }
    }

    stream->ring_buffer_read_pos_.store(read_pos, std::memory_order_release);
    
    return paContinue;
}

