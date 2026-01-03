"""
音声ファイル出力ユーティリティ

Minnaert波形をWAVファイルとして出力する機能を提供します。
"""

import numpy as np
from scipy.io import wavfile
from typing import Tuple, Optional

try:
    from .minnaert_source import generate_minnaert_waveform
except ImportError:
    from src.physics.minnaert_source import generate_minnaert_waveform


def save_minnaert_waveform_to_wav(
    bubble_radius_m: float,
    water_level_m: float = 0.0,
    duration_s: float = 0.1,
    sample_rate_hz: float = 48000.0,
    output_filename: Optional[str] = None,
    normalize: bool = True,
    volume: float = 0.8
) -> str:
    """
    Minnaert波形をWAVファイルとして保存
    
    Args:
        bubble_radius_m: 気泡半径 [m]
        water_level_m: 水位 [m]
        duration_s: 波形の持続時間 [s]
        sample_rate_hz: サンプリングレート [Hz]
        output_filename: 出力ファイル名（Noneの場合は自動生成）
        normalize: 正規化するかどうか
        volume: 音量（0.0～1.0、normalize=Trueの場合のみ有効）
    
    Returns:
        保存されたファイル名
    """
    # 波形生成
    time, waveform, params = generate_minnaert_waveform(
        bubble_radius_m, water_level_m, duration_s, sample_rate_hz
    )
    
    # 正規化
    if normalize:
        max_amplitude = np.max(np.abs(waveform))
        if max_amplitude > 0:
            waveform_normalized = waveform / max_amplitude * volume
        else:
            waveform_normalized = waveform
    else:
        waveform_normalized = waveform
    
    # 16-bit PCM形式に変換
    waveform_int16 = np.int16(waveform_normalized * 32767)
    
    # ファイル名の生成
    if output_filename is None:
        radius_mm = int(bubble_radius_m * 1000)
        freq_hz = int(params['minnaert_frequency_hz'])
        output_filename = f'minnaert_bubble_{radius_mm}mm_{freq_hz}Hz.wav'
    
    # WAVファイルとして保存
    wavfile.write(output_filename, int(sample_rate_hz), waveform_int16)
    
    return output_filename


def save_multiple_bubbles_to_wav(
    bubble_params: list,
    sample_rate_hz: float = 48000.0,
    output_filename: str = 'combined_bubbles.wav',
    volume: float = 0.8
) -> str:
    """
    複数の気泡音を合成してWAVファイルとして保存
    
    Args:
        bubble_params: 気泡パラメータのリスト
            [(bubble_radius_m, water_level_m, duration_s, delay_s), ...]
        sample_rate_hz: サンプリングレート [Hz]
        output_filename: 出力ファイル名
        volume: 音量（0.0～1.0）
    
    Returns:
        保存されたファイル名
    """
    # 最大時間を計算
    max_time = max([delay + duration for _, _, duration, delay in bubble_params])
    total_samples = int(max_time * sample_rate_hz)
    combined_waveform = np.zeros(total_samples)
    
    # 各気泡音を合成
    for bubble_radius_m, water_level_m, duration_s, delay_s in bubble_params:
        time, waveform, _ = generate_minnaert_waveform(
            bubble_radius_m, water_level_m, duration_s, sample_rate_hz
        )
        
        # 遅延を考慮して配置
        start_idx = int(delay_s * sample_rate_hz)
        end_idx = start_idx + len(waveform)
        if end_idx <= total_samples:
            combined_waveform[start_idx:end_idx] += waveform
    
    # 正規化
    max_amplitude = np.max(np.abs(combined_waveform))
    if max_amplitude > 0:
        combined_waveform = combined_waveform / max_amplitude * volume
    
    # 16-bit PCM形式に変換
    waveform_int16 = np.int16(combined_waveform * 32767)
    
    # WAVファイルとして保存
    wavfile.write(output_filename, int(sample_rate_hz), waveform_int16)
    
    return output_filename


if __name__ == '__main__':
    # テスト: 個別の気泡音を生成
    print("個別の気泡音を生成中...")
    test_cases = [
        (0.5e-3, 0.1, "小さな気泡"),
        (1.0e-3, 0.3, "中程度の気泡"),
        (2.0e-3, 0.5, "大きな気泡"),
    ]
    
    for radius_m, water_level_m, desc in test_cases:
        filename = save_minnaert_waveform_to_wav(
            radius_m, water_level_m, duration_s=0.2
        )
        print(f"  {desc}: {filename}")
    
    # テスト: 複数の気泡音を合成
    print("\n複数の気泡音を合成中...")
    bubble_params = [
        (1.0e-3, 0.3, 0.2, 0.0),   # 0秒から開始
        (1.5e-3, 0.3, 0.2, 0.3),   # 0.3秒から開始
        (2.0e-3, 0.3, 0.2, 0.6),   # 0.6秒から開始
    ]
    filename = save_multiple_bubbles_to_wav(bubble_params)
    print(f"  合成波形: {filename}")

