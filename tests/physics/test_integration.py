"""
Phase 1: 物理モデルの統合テスト
"""

import numpy as np
import pytest
from src.physics.drop_physics import calculate_collision_parameters
from src.physics.regime_detection import detect_bubble_regime
from src.physics.minnaert_source import generate_minnaert_waveform


def test_end_to_end():
    """エンドツーエンドテスト: 水滴パラメータから音源波形まで"""
    # テストケース: 水滴半径2mm, 落下高さ0.5m, 水温20°C
    drop_radius_mm = 2.0
    fall_height_m = 0.5
    temperature_c = 20.0
    water_level_m = 0.3
    
    # Step 1: 衝突物理パラメータの計算
    v, we, fr = calculate_collision_parameters(drop_radius_mm, fall_height_m, temperature_c)
    
    assert v > 0
    assert we > 0
    assert fr > 0
    
    # Step 2: レジーム判定
    is_bubble, bubble_radius = detect_bubble_regime(we, fr)
    
    if is_bubble:
        # Step 3: Minnaert波形生成
        time, waveform, params = generate_minnaert_waveform(
            bubble_radius, water_level_m
        )
        
        assert len(time) == len(waveform)
        assert params['minnaert_frequency_hz'] > 0


def test_physical_validity():
    """物理的妥当性の検証"""
    # 複数のテストケースで物理的妥当性を確認
    test_cases = [
        (1.0, 0.1, 20.0),
        (2.0, 0.5, 20.0),
        (3.0, 1.0, 20.0),
    ]
    
    for radius_mm, height_m, temp_c in test_cases:
        v, we, fr = calculate_collision_parameters(radius_mm, height_m, temp_c)
        
        # 物理的に妥当な範囲内であることを確認
        assert 0 < v < 10  # 衝突速度は10m/s以下が妥当
        assert 0 < we < 2000  # ウェーバー数は妥当な範囲（大きな水滴で1000を超える場合がある）
        assert 0 < fr < 1000  # フルード数は妥当な範囲


def test_regime_map_consistency():
    """レジームマップ整合性の検証（適合率100%）"""
    # 境界付近のパラメータで多数試行
    test_cases = []
    
    for fr in [5.0, 10.0, 15.0, 20.0]:
        we_lower = 41.3 * (fr ** 0.179)
        we_upper = 48.3 * (fr ** 0.247)
        
        # 境界内
        test_cases.append((we_lower + 1.0, fr, True))
        test_cases.append((we_upper - 1.0, fr, True))
        
        # 境界外
        test_cases.append((we_lower - 1.0, fr, False))
        test_cases.append((we_upper + 1.0, fr, False))
    
    # すべてのテストケースで適合率100%を確認
    for we, fr, expected in test_cases:
        is_bubble, _ = detect_bubble_regime(we, fr)
        assert is_bubble == expected, f"We={we}, Fr={fr}, expected={expected}, got={is_bubble}"


if __name__ == '__main__':
    pytest.main([__file__, '-v'])

