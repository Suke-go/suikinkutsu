"""
Task 1.1: 衝突物理パラメータ算出

水滴の落下パラメータから、ウェーバー数とフルード数を計算します。
"""

import numpy as np
from typing import Tuple


# 物理定数
GRAVITY = 9.8  # m/s²
ATMOSPHERIC_PRESSURE = 101325.0  # Pa (1 atm)

# 水温による水の物性値テーブル (10°C, 20°C, 30°C)
WATER_TEMPERATURE_TABLE = {
    'temperatures': np.array([10.0, 20.0, 30.0]),  # °C
    'density': np.array([999.7, 998.2, 995.7]),  # kg/m³
    'surface_tension': np.array([0.0742, 0.0728, 0.0712]),  # N/m
    'viscosity': np.array([1.307e-3, 1.002e-3, 0.797e-3]),  # Pa·s
}


def get_water_properties(temperature_c: float) -> Tuple[float, float, float]:
    """
    水温から水の物性値を補間して取得
    
    Args:
        temperature_c: 水温 [°C]
    
    Returns:
        (density, surface_tension, viscosity): 
            - density: 水の密度 [kg/m³]
            - surface_tension: 表面張力 [N/m]
            - viscosity: 動粘度 [Pa·s]
    """
    temps = WATER_TEMPERATURE_TABLE['temperatures']
    density = np.interp(temperature_c, temps, WATER_TEMPERATURE_TABLE['density'])
    surface_tension = np.interp(temperature_c, temps, WATER_TEMPERATURE_TABLE['surface_tension'])
    viscosity = np.interp(temperature_c, temps, WATER_TEMPERATURE_TABLE['viscosity'])
    
    return density, surface_tension, viscosity


def calculate_collision_parameters(
    drop_radius_mm: float,
    fall_height_m: float,
    temperature_c: float = 20.0
) -> Tuple[float, float, float]:
    """
    水滴の衝突物理パラメータを計算
    
    Args:
        drop_radius_mm: 水滴半径 [mm]
        fall_height_m: 落下高さ [m]
        temperature_c: 水温 [°C] (デフォルト: 20°C)
    
    Returns:
        (collision_velocity, weber_number, froude_number):
            - collision_velocity: 衝突速度 [m/s]
            - weber_number: ウェーバー数 (無次元)
            - froude_number: フルード数 (無次元)
    """
    # 水滴の直径 [m]
    drop_diameter = drop_radius_mm * 2.0e-3
    
    # 衝突速度の計算: U = sqrt(2 * g * h)
    collision_velocity = np.sqrt(2.0 * GRAVITY * fall_height_m)
    
    # 水の物性値を取得
    density, surface_tension, _ = get_water_properties(temperature_c)
    
    # ウェーバー数の計算: We = (ρ * U² * D) / σ
    # 慣性力と表面張力の比
    weber_number = (density * collision_velocity ** 2 * drop_diameter) / surface_tension
    
    # フルード数の計算: Fr = U² / (g * D)
    # 慣性力と重力の比
    froude_number = (collision_velocity ** 2) / (GRAVITY * drop_diameter)
    
    return collision_velocity, weber_number, froude_number


if __name__ == '__main__':
    # テストケース
    test_cases = [
        (1.0, 0.1, 20.0),  # 半径1mm, 高さ0.1m, 20°C
        (2.0, 0.5, 20.0),  # 半径2mm, 高さ0.5m, 20°C
        (3.0, 1.0, 20.0),  # 半径3mm, 高さ1.0m, 20°C
    ]
    
    print("Task 1.1: 衝突物理パラメータ算出 - テストケース")
    print("=" * 60)
    
    for radius_mm, height_m, temp_c in test_cases:
        v, we, fr = calculate_collision_parameters(radius_mm, height_m, temp_c)
        print(f"\n水滴半径: {radius_mm} mm, 落下高さ: {height_m} m, 水温: {temp_c} °C")
        print(f"  衝突速度: {v:.3f} m/s")
        print(f"  ウェーバー数: {we:.3f}")
        print(f"  フルード数: {fr:.3f}")

