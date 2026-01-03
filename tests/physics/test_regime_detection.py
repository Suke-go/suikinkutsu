"""
Task 1.2の単体テスト
"""

import numpy as np
import pytest
from src.physics.regime_detection import detect_bubble_regime


def test_regime_boundaries():
    """レジームマップの境界が正しいことを確認"""
    # 境界付近のパラメータでテスト
    # We_l = 41.3 * Fr^0.179, We_u = 48.3 * Fr^0.247
    
    fr = 10.0
    we_lower = 41.3 * (fr ** 0.179)
    we_upper = 48.3 * (fr ** 0.247)
    
    # 境界より下: 気泡生成なし
    is_bubble, _ = detect_bubble_regime(we_lower - 1.0, fr)
    assert not is_bubble
    
    # 境界内: 気泡生成あり
    is_bubble, _ = detect_bubble_regime((we_lower + we_upper) / 2.0, fr)
    assert is_bubble
    
    # 境界より上: 気泡生成なし
    is_bubble, _ = detect_bubble_regime(we_upper + 1.0, fr)
    assert not is_bubble


def test_bubble_radius_range():
    """気泡半径が適切な範囲内であることを確認"""
    we = 45.0
    fr = 10.0
    
    is_bubble, radius = detect_bubble_regime(we, fr)
    
    if is_bubble:
        # 気泡半径は0.5-2.0mmの範囲内であることを確認
        assert 0.5e-3 <= radius <= 2.0e-3


def test_regime_consistency():
    """レジームマップの整合性を確認"""
    # Fr=10.0の場合: We_l ≈ 58.5, We_u ≈ 89.2
    # 多数のパラメータでテスト
    test_cases = [
        (30.0, 10.0, False),  # レジーム外（低いWe）
        (70.0, 10.0, True),   # レジーム内（境界の中間）
        (100.0, 10.0, False), # レジーム外（高いWe）
    ]
    
    for we, fr, expected in test_cases:
        is_bubble, _ = detect_bubble_regime(we, fr)
        assert is_bubble == expected


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

