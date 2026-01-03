"""
Task 1.2: レジーム判定と気泡パラメータ予測

Oguz & Prosperettiのレジームマップを用いて、気泡生成の有無を判定し、
生成される気泡の半径を予測します。
"""

import numpy as np
from typing import Tuple, Optional


def detect_bubble_regime(
    weber_number: float,
    froude_number: float
) -> Tuple[bool, Optional[float]]:
    """
    レジームマップを用いて気泡生成を判定し、気泡半径を予測
    
    Oguz & Prosperettiのレジームマップ:
    - 下限: We_l = 41.3 * Fr^0.179
    - 上限: We_u = 48.3 * Fr^0.247
    
    Args:
        weber_number: ウェーバー数 (無次元)
        froude_number: フルード数 (無次元)
    
    Returns:
        (is_bubble, bubble_radius):
            - is_bubble: 気泡が生成されるかどうか (bool)
            - bubble_radius: 気泡半径 [m] (is_bubble=Trueの場合のみ有効、Noneの場合は無効)
    """
    # レジームマップの境界を計算
    weber_lower = 41.3 * (froude_number ** 0.179)
    weber_upper = 48.3 * (froude_number ** 0.247)
    
    # レジームマップ内かどうかを判定
    # 注意: 境界値は含まない（厳密な不等式）
    is_bubble = (weber_lower < weber_number) and (weber_number < weber_upper)
    
    if not is_bubble:
        return False, None
    
    # 気泡半径の予測
    # Pumphreyらの実験データに基づく確率的な予測
    # 簡易実装: ウェーバー数とフルード数から線形補間で推定
    # 実際の実装では、実験データに基づくより正確なモデルが必要
    
    # 実験値からの補間（簡易版）
    # 実際の実装では、Pumphreyの実験データテーブルを使用
    # ここでは簡易的な関係式を使用
    # 気泡半径は水滴径の0.1-0.3倍程度と仮定
    # より正確には、実験データから補間する必要がある
    
    # 簡易実装: ウェーバー数とフルード数から推定
    # 実際の実装では、実験データテーブルを参照
    estimated_ratio = 0.15 + 0.1 * (weber_number - weber_lower) / (weber_upper - weber_lower)
    
    # 水滴径を推定（WeとFrから逆算）
    # We = (ρ * U² * D) / σ, Fr = U² / (g * D)
    # より正確には、水滴径を引数として受け取る必要がある
    # ここでは簡易的に、WeとFrから推定
    # 実際の実装では、水滴径を引数として受け取る
    
    # 注意: この実装は簡易版です
    # 実際の実装では、Pumphreyの実験データに基づく
    # より正確なモデルが必要です
    
    # 暫定的な実装: 気泡半径を0.5-2.0mmの範囲で推定
    bubble_radius_mm = 0.5 + 1.5 * (weber_number - weber_lower) / (weber_upper - weber_lower)
    bubble_radius = bubble_radius_mm * 1e-3  # mm to m
    
    return True, bubble_radius


def predict_bubble_radius_from_drop(
    drop_radius_mm: float,
    weber_number: float,
    froude_number: float
) -> Optional[float]:
    """
    水滴径から気泡半径を予測（より正確な実装）
    
    Args:
        drop_radius_mm: 水滴半径 [mm]
        weber_number: ウェーバー数
        froude_number: フルード数
    
    Returns:
        気泡半径 [m] (気泡が生成される場合のみ)
    """
    is_bubble, bubble_radius = detect_bubble_regime(weber_number, froude_number)
    
    if not is_bubble:
        return None
    
    # Pumphreyの実験データに基づく補間
    # 実際の実装では、実験データテーブルを参照
    # ここでは簡易的な関係式を使用
    
    # 実験値: 気泡半径は水滴径の0.1-0.3倍程度
    # より正確には、実験データから補間
    ratio = 0.1 + 0.2 * np.random.random()  # 簡易的な確率分布
    
    bubble_radius = drop_radius_mm * ratio * 1e-3  # mm to m
    
    return bubble_radius


if __name__ == '__main__':
    # テストケース: 境界付近のパラメータ
    # Fr=10.0の場合: We_l ≈ 41.3*10^0.179 ≈ 62.4, We_u ≈ 48.3*10^0.247 ≈ 85.3
    test_cases = [
        (30.0, 10.0),  # レジーム外（低いWe）
        (70.0, 10.0),  # レジーム内（境界の中間）
        (100.0, 10.0), # レジーム外（高いWe）
        (50.0, 5.0),   # レジーム内（低いFr、We_l≈52.8, We_u≈75.5）
        (80.0, 20.0),  # レジーム内（高いFr、We_l≈65.2, We_u≈105.8）
    ]
    
    print("Task 1.2: レジーム判定と気泡パラメータ予測 - テストケース")
    print("=" * 60)
    
    for we, fr in test_cases:
        is_bubble, radius = detect_bubble_regime(we, fr)
        print(f"\nWe = {we:.2f}, Fr = {fr:.2f}")
        if is_bubble:
            print(f"  → 気泡生成: あり, 気泡半径: {radius*1000:.3f} mm")
        else:
            print(f"  → 気泡生成: なし")
