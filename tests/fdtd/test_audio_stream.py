"""
AudioStreamの動作確認テスト

Phase 4: PortAudio統合とリスナー収音のテスト
"""

import pytest
import numpy as np
import sys
import os
import time

# CUDAランタイムライブラリのPATH設定
cuda_paths = [
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.0\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.1\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.3\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin",
]

if 'CUDA_PATH' in os.environ:
    cuda_bin = os.path.join(os.environ['CUDA_PATH'], 'bin')
    if cuda_bin not in cuda_paths:
        cuda_paths.insert(0, cuda_bin)

for cuda_bin in cuda_paths:
    if os.path.exists(cuda_bin):
        if sys.platform == 'win32':
            if hasattr(os, 'add_dll_directory'):
                os.add_dll_directory(cuda_bin)
            current_path = os.environ.get('PATH', '')
            if cuda_bin not in current_path:
                os.environ['PATH'] = cuda_bin + os.pathsep + current_path
        break

# ビルドディレクトリをPythonパスに追加
build_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'build', 'Release')
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)

# Phase 3のモジュール
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError:
    FDTD_AVAILABLE = False

# Phase 4のモジュール（オプション）
try:
    import audio_module
    AUDIO_AVAILABLE = True
except ImportError:
    AUDIO_AVAILABLE = False


@pytest.mark.skipif(not (FDTD_AVAILABLE and AUDIO_AVAILABLE), 
                    reason="Required modules not available")
class TestAudioStream:
    """AudioStreamの動作確認テスト"""
    
    def test_audio_stream_initialization(self):
        """AudioStreamの初期化テスト"""
        audio_stream = audio_module.AudioStream(sample_rate=48000, frames_per_buffer=256)
        
        assert not audio_stream.is_active(), "Stream should not be active after initialization"
        
        # クリーンアップ
        audio_stream.stop()
    
    def test_listener_position_setting(self):
        """リスナー位置の設定テスト"""
        audio_stream = audio_module.AudioStream()
        
        listener_x, listener_y, listener_z = 32, 32, 32
        audio_stream.set_listener_position(listener_x, listener_y, listener_z)

        audio_stream.stop()
    
    def test_pressure_field_registration(self):
        """圧力場の登録テスト"""
        if not FDTD_AVAILABLE:
            pytest.skip("fdtd_module not available")
        
        # FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01
        dt = 1.0 / 48000.0
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # AudioStreamの初期化
        audio_stream = audio_module.AudioStream()

        # Register a swap-safe pointer handle from the solver
        pressure_ptr_handle = solver.get_current_pressure_ptr_handle()
        audio_stream.register_pressure_field_ptr_handle(pressure_ptr_handle, nx, ny, nz)
        
        
        audio_stream.stop()
    
    @pytest.mark.skip(reason="Requires PortAudio library and audio hardware")
    def test_audio_stream_start_stop(self):
        """AudioStreamの開始/停止テスト"""
        if not FDTD_AVAILABLE:
            pytest.skip("fdtd_module not available")
        
        # FDTDソルバーの初期化
        nx, ny, nz = 64, 64, 64
        dx = dy = dz = 0.01
        dt = 1.0 / 48000.0
        sound_speed = 343.0
        
        solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, sound_speed)
        
        # 初期圧力場を設定
        pressure = np.zeros((nz, ny, nx), dtype=np.float32)
        solver.set_pressure(pressure)
        
        # AudioStreamの初期化
        audio_stream = audio_module.AudioStream()
        
        # リスナー位置の設定
        listener_x, listener_y, listener_z = nx // 2, ny // 2, nz // 2
        audio_stream.set_listener_position(listener_x, listener_y, listener_z)
        
        # 注意: register_pressure_fieldはCUDAデバイスメモリポインタを必要とするため、
        # Pythonから直接呼び出すことはできません
        # 実際の使用では、C++レベルでFDTDソルバーとAudioStreamを統合する必要があります
        
        # ストリームの開始（PortAudioが利用可能な場合のみ）
        # if audio_stream.start():
        #     assert audio_stream.is_active(), "Stream should be active after start()"
        #     
        #     # 短時間実行
        #     time.sleep(0.1)
        #     
        #     audio_stream.stop()
        #     assert not audio_stream.is_active(), "Stream should not be active after stop()"
        # else:
        #     pytest.skip("PortAudio not available or audio device not found")
        
        audio_stream.stop()

