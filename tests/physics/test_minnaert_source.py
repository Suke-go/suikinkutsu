"""
Task 1.3の単体テスト
"""

import numpy as np
import pytest
from src.physics.minnaert_source import (
    ATMOSPHERIC_PRESSURE,
    GRAVITY,
    SOUND_SPEED_WATER,
    WATER_DENSITY,
    WATER_VISCOSITY,
    calculate_minnaert_frequency,
    calculate_damping_coefficients,
    generate_minnaert_waveform,
    calculate_polytropic_index,
)


def test_minnaert_frequency_accuracy():
    """Minnaert周波数の精度を確認（誤差 < 1.0%）"""
    # 既知の値でテスト
    # 半径2mmの気泡、水位0.3m
    radius = 2.0e-3  # 2mm
    water_level = 0.3  # 0.3m
    
    freq = calculate_minnaert_frequency(radius, water_level, medium_density=WATER_DENSITY)
    static_pressure = ATMOSPHERIC_PRESSURE + WATER_DENSITY * GRAVITY * water_level
    kappa = calculate_polytropic_index(radius)
    expected_freq = (1.0 / (2.0 * np.pi * radius)) * np.sqrt(
        3.0 * kappa * static_pressure / WATER_DENSITY
    )
    
    # 理論値との比較（簡易チェック）
    # 実際の実装では、より正確な理論値と比較
    assert freq > 0
    assert np.isclose(freq, expected_freq, rtol=1e-3)


def test_damping_coefficients():
    """減衰係数の計算が正しいことを確認"""
    radius = 1.0e-3  # 1mm
    freq = calculate_minnaert_frequency(radius, medium_density=WATER_DENSITY)
    
    delta_rad, delta_vis, delta_th, delta_total = calculate_damping_coefficients(
        radius,
        freq,
        medium_density=WATER_DENSITY,
        sound_speed=SOUND_SPEED_WATER,
        dynamic_viscosity=WATER_VISCOSITY,
    )
    
    # すべて正の値であることを確認
    assert delta_rad > 0
    assert delta_vis > 0
    assert delta_th > 0
    assert delta_total > 0
    
    # 総減衰が各成分の和であることを確認
    assert np.isclose(delta_total, delta_rad + delta_vis + delta_th, rtol=1e-6)


def test_waveform_generation():
    """波形生成が正しく動作することを確認"""
    radius = 1.0e-3
    water_level = 0.3
    
    time, waveform, params = generate_minnaert_waveform(
        radius,
        water_level,
        medium_density=WATER_DENSITY,
        sound_speed=SOUND_SPEED_WATER,
        dynamic_viscosity=WATER_VISCOSITY,
    )
    
    # 波形の長さが正しいことを確認
    assert len(time) == len(waveform)
    
    # パラメータが正しく設定されていることを確認
    assert 'minnaert_frequency_hz' in params
    assert params['minnaert_frequency_hz'] > 0


def test_polytropic_index_range():
    """ポリトロピック指数が適切な範囲内であることを確認"""
    # 0.5mm以下: κ ≈ 1.0
    kappa = calculate_polytropic_index(0.4e-3)
    assert np.isclose(kappa, 1.0, rtol=0.1)
    
    # 2mm以上: κ ≈ 1.4
    kappa = calculate_polytropic_index(2.5e-3)
    assert np.isclose(kappa, 1.4, rtol=0.1)
    
    # その間: 1.0 < κ < 1.4
    kappa = calculate_polytropic_index(1.0e-3)
    assert 1.0 < kappa < 1.4


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

