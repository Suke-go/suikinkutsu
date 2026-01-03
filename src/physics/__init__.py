"""
水琴窟物理計算合成システム - モジュール1: 物理演算エンジン

このモジュールは、水滴の物理パラメータから気泡生成を判定し、
FDTDグリッドに注入する音源信号を生成します。
"""

from .drop_physics import calculate_collision_parameters
from .regime_detection import detect_bubble_regime
from .minnaert_source import (
    calculate_acoustic_impedance,
    calculate_pressure_transmission_coefficient,
    calculate_pressure_transmission_coefficient_spherical,
    calculate_spherical_wave_impedance,
    apply_spherical_pressure_transmission,
    generate_minnaert_waveform,
)
from .audio_export import save_minnaert_waveform_to_wav, save_multiple_bubbles_to_wav

__all__ = [
    'calculate_collision_parameters',
    'detect_bubble_regime',
    'calculate_acoustic_impedance',
    'calculate_pressure_transmission_coefficient',
    'calculate_pressure_transmission_coefficient_spherical',
    'calculate_spherical_wave_impedance',
    'apply_spherical_pressure_transmission',
    'generate_minnaert_waveform',
    'save_minnaert_waveform_to_wav',
    'save_multiple_bubbles_to_wav',
]

