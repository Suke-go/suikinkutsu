"""
Task 1.1の単体テスト
"""

import numpy as np
import pytest
from src.physics.drop_physics import (
    calculate_collision_parameters,
    get_water_properties,
)


def test_collision_velocity():
    """衝突速度の計算が正しいことを確認"""
    # 既知の値でテスト: h = 0.5m → v = sqrt(2*9.8*0.5) ≈ 3.13 m/s
    _, _, _ = calculate_collision_parameters(1.0, 0.5, 20.0)
    v, _, _ = calculate_collision_parameters(1.0, 0.5, 20.0)
    expected_v = np.sqrt(2.0 * 9.8 * 0.5)
    assert np.isclose(v, expected_v, rtol=1e-3)


def test_water_properties():
    """水温補正テーブルが正しく動作することを確認"""
    density, surface_tension, viscosity = get_water_properties(20.0)
    
    # 20°Cでの値が適切な範囲内にあることを確認
    assert 998.0 < density < 999.0
    assert 0.072 < surface_tension < 0.073
    assert 1.0e-3 < viscosity < 1.1e-3


def test_weber_froude_calculation():
    """ウェーバー数・フルード数の計算が正しいことを確認"""
    v, we, fr = calculate_collision_parameters(2.0, 0.5, 20.0)
    
    # 値が正の値であることを確認
    assert v > 0
    assert we > 0
    assert fr > 0
    
    # 物理的に妥当な範囲内であることを確認
    assert 0 < we < 1000
    assert 0 < fr < 1000


def test_temperature_interpolation():
    """水温補正が正しく補間されることを確認"""
    # 10°C, 20°C, 30°Cでの値を確認
    for temp in [10.0, 20.0, 30.0]:
        density, _, _ = get_water_properties(temp)
        assert density > 0


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

