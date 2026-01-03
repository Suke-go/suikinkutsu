"""
Task 1.3: Minnaert波形生成

気泡のMinnaert共鳴周波数と減衰を考慮した音源波形を生成します。
"""

import numpy as np
from typing import Tuple, Optional


# 物理定数
GRAVITY = 9.8  # m/s²
ATMOSPHERIC_PRESSURE = 101325.0  # Pa (1 atm)
WATER_DENSITY = 998.2  # kg/m³ (20°C)
AIR_DENSITY = 1.204  # kg/m³ (20°C, 1 atm)
AIR_GAMMA = 1.4  # 空気の比熱比（断熱指数）
SOUND_SPEED_AIR = 343.0  # m/s (20C)
SOUND_SPEED_WATER = 1482.0  # m/s (20°C)
WATER_VISCOSITY = 1.002e-3  # Pa·s (20°C)
AIR_VISCOSITY = 1.81e-5  # Pa*s (20C)
AIR_SPECIFIC_HEAT_CP = 1005.0  # J/(kg*K)
AIR_THERMAL_CONDUCTIVITY = 0.0257  # W/(m·K) (20°C)


def calculate_acoustic_impedance(density_kg_m3: float, sound_speed_m_s: float) -> float:
    """Return acoustic impedance Z = rho * c."""
    if density_kg_m3 <= 0.0:
        raise ValueError("density_kg_m3 must be positive")
    if sound_speed_m_s <= 0.0:
        raise ValueError("sound_speed_m_s must be positive")
    return density_kg_m3 * sound_speed_m_s


def calculate_pressure_transmission_coefficient(
    incident_density_kg_m3: float,
    incident_sound_speed_m_s: float,
    transmitted_density_kg_m3: float,
    transmitted_sound_speed_m_s: float,
) -> float:
    """
    Pressure transmission coefficient at normal incidence for plane waves.
    T_p = 2 Z2 / (Z1 + Z2)
    For spherical waves near an interface, use
    calculate_pressure_transmission_coefficient_spherical or
    apply_spherical_pressure_transmission.
    """
    z_incident = calculate_acoustic_impedance(incident_density_kg_m3, incident_sound_speed_m_s)
    z_transmitted = calculate_acoustic_impedance(transmitted_density_kg_m3, transmitted_sound_speed_m_s)
    return 2.0 * z_transmitted / (z_incident + z_transmitted)


def calculate_spherical_wave_impedance(
    density_kg_m3: float,
    sound_speed_m_s: float,
    frequency_hz: float,
    distance_m: float,
) -> complex:
    """Return complex impedance for a spherical wave at distance_m."""
    if density_kg_m3 <= 0.0:
        raise ValueError("density_kg_m3 must be positive")
    if sound_speed_m_s <= 0.0:
        raise ValueError("sound_speed_m_s must be positive")
    if frequency_hz < 0.0:
        raise ValueError("frequency_hz must be non-negative")
    if distance_m <= 0.0:
        raise ValueError("distance_m must be positive")
    if frequency_hz == 0.0:
        return density_kg_m3 * sound_speed_m_s
    k = 2.0 * np.pi * frequency_hz / sound_speed_m_s
    return density_kg_m3 * sound_speed_m_s * (1.0 + 1.0 / (1j * k * distance_m))


def calculate_pressure_transmission_coefficient_spherical(
    incident_density_kg_m3: float,
    incident_sound_speed_m_s: float,
    transmitted_density_kg_m3: float,
    transmitted_sound_speed_m_s: float,
    frequency_hz: float,
    incident_distance_m: float,
    use_phase: bool = True,
):
    """
    Approximate pressure transmission coefficient at normal incidence for a
    spherical wave by using the local spherical-wave impedance.
    """
    z_incident = calculate_spherical_wave_impedance(
        incident_density_kg_m3,
        incident_sound_speed_m_s,
        frequency_hz,
        incident_distance_m,
    )
    z_transmitted = calculate_acoustic_impedance(transmitted_density_kg_m3, transmitted_sound_speed_m_s)
    coeff = 2.0 * z_transmitted / (z_incident + z_transmitted)
    if use_phase:
        return coeff
    return abs(coeff)


def apply_spherical_pressure_transmission(
    waveform: np.ndarray,
    sample_rate_hz: float,
    incident_density_kg_m3: float,
    incident_sound_speed_m_s: float,
    transmitted_density_kg_m3: float,
    transmitted_sound_speed_m_s: float,
    incident_distance_m: float,
    use_phase: bool = True,
) -> np.ndarray:
    """
    Apply a frequency-dependent transmission filter for a spherical wave.
    Falls back to the plane-wave coefficient when incident_distance_m <= 0.
    """
    waveform = np.asarray(waveform, dtype=np.float64)
    if waveform.size == 0:
        return waveform.astype(np.float32)
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be positive")
    if incident_density_kg_m3 <= 0.0:
        raise ValueError("incident_density_kg_m3 must be positive")
    if incident_sound_speed_m_s <= 0.0:
        raise ValueError("incident_sound_speed_m_s must be positive")
    if transmitted_density_kg_m3 <= 0.0:
        raise ValueError("transmitted_density_kg_m3 must be positive")
    if transmitted_sound_speed_m_s <= 0.0:
        raise ValueError("transmitted_sound_speed_m_s must be positive")
    if incident_distance_m <= 0.0:
        coeff = calculate_pressure_transmission_coefficient(
            incident_density_kg_m3,
            incident_sound_speed_m_s,
            transmitted_density_kg_m3,
            transmitted_sound_speed_m_s,
        )
        return (waveform * coeff).astype(np.float32)

    freqs = np.fft.rfftfreq(waveform.size, d=1.0 / sample_rate_hz)
    k = 2.0 * np.pi * freqs / incident_sound_speed_m_s
    inv_term = np.zeros_like(k, dtype=np.complex128)
    mask = k > 0.0
    inv_term[mask] = 1.0 / (1j * k[mask] * incident_distance_m)
    z_incident = incident_density_kg_m3 * incident_sound_speed_m_s * (1.0 + inv_term)
    z_transmitted = transmitted_density_kg_m3 * transmitted_sound_speed_m_s
    coeff = 2.0 * z_transmitted / (z_incident + z_transmitted)
    if not use_phase:
        coeff = np.abs(coeff)

    spectrum = np.fft.rfft(waveform)
    spectrum *= coeff
    transmitted = np.fft.irfft(spectrum, n=waveform.size)
    return transmitted.astype(np.float32)


def calculate_polytropic_index(bubble_radius_m: float) -> float:
    """
    気泡半径に応じたポリトロピック指数を計算
    
    微細な気泡（半径0.5mm〜2mm程度）では、熱伝導の影響が無視できず、
    等温変化（κ=1.0）と断熱変化（κ=1.4）の中間的な挙動を示します。
    
    Args:
        bubble_radius_m: 気泡半径 [m]
    
    Returns:
        ポリトロピック指数 κ (1.0〜1.4の範囲)
    """
    # 気泡半径に応じた補間
    # 0.5mm以下: ほぼ等温 (κ ≈ 1.0)
    # 2mm以上: ほぼ断熱 (κ ≈ 1.4)
    # その間: 線形補間
    
    radius_mm = bubble_radius_m * 1000.0  # m to mm
    
    if radius_mm <= 0.5:
        kappa = 1.0
    elif radius_mm >= 2.0:
        kappa = 1.4
    else:
        # 線形補間: 0.5mm → 1.0, 2.0mm → 1.4
        kappa = 1.0 + 0.4 * (radius_mm - 0.5) / (2.0 - 0.5)
    
    return kappa


def calculate_minnaert_frequency(
    bubble_radius_m: float,
    water_level_m: float = 0.0,
    medium_density: float = WATER_DENSITY
) -> float:
    """
    Minnaert共鳴周波数を計算
    
    f_M = (1 / (2π * R₀)) * sqrt(3 * κ * p₀ / ρ)
    
    Args:
        bubble_radius_m: 気泡半径 [m]
        water_level_m: 水位 [m] (静水圧の計算に使用)
    
    Returns:
        Minnaert周波数 [Hz]
    """
    # 静水圧の計算: p₀ = 大気圧 + 水圧
    hydrostatic_pressure = medium_density * GRAVITY * water_level_m
    static_pressure = ATMOSPHERIC_PRESSURE + hydrostatic_pressure
    
    # ポリトロピック指数
    kappa = calculate_polytropic_index(bubble_radius_m)
    
    # Minnaert周波数の計算
    minnaert_freq = (1.0 / (2.0 * np.pi * bubble_radius_m)) * \
                    np.sqrt(3.0 * kappa * static_pressure / medium_density)
    
    return minnaert_freq


def calculate_damping_coefficients(
    bubble_radius_m: float,
    minnaert_freq: float,
    medium_density: float = WATER_DENSITY,
    sound_speed: float = SOUND_SPEED_WATER,
    dynamic_viscosity: float = WATER_VISCOSITY,
    thermal_conductivity: float = AIR_THERMAL_CONDUCTIVITY,
    gas_gamma: float = AIR_GAMMA,
    gas_density: float = AIR_DENSITY,
) -> Tuple[float, float, float, float]:
    """
    気泡振動の減衰係数を計算
    
    δ_total = δ_rad + δ_vis + δ_th
    
    Args:
        bubble_radius_m: 気泡半径 [m]
        minnaert_freq: Minnaert周波数 [Hz]
    
    Returns:
        (δ_rad, δ_vis, δ_th, δ_total):
            - δ_rad: 放射減衰 [1/s]
            - δ_vis: 粘性減衰 [1/s]
            - δ_th: 熱的減衰 [1/s]
            - δ_total: 総減衰係数 [1/s]
    """
    omega = 2.0 * np.pi * minnaert_freq  # 角周波数 [rad/s]
    k = omega / sound_speed  # 波数 [1/m]
    
    # Radiation damping: convert dimensionless (k * R0) to [1/s].
    # implementationplan.md:86 gives k * R0; multiply by omega for exp(-delta_total t).
    # Energy loss via acoustic radiation.
    delta_rad = omega * k * bubble_radius_m
    
    # Viscous damping: convert dimensionless 4*mu/(rho*omega*R0^2) to [1/s].
    # (omega cancels, so use 4*mu/(rho*R0^2)).
    delta_vis = 4.0 * dynamic_viscosity / (medium_density * bubble_radius_m ** 2)
    
    # 熱的減衰: δ_th
    # 気体の圧縮膨張に伴う熱伝導による損失
    # 簡易実装: 文献9の式を参照
    # より正確には、気泡内の温度分布を考慮する必要がある
    # ここでは簡易的な近似式を使用
    thermal_diffusivity = thermal_conductivity / (gas_density * AIR_SPECIFIC_HEAT_CP)  # 空気の熱拡散率
    delta_th = 3.0 * (gas_gamma - 1.0) * thermal_diffusivity / (bubble_radius_m ** 2)
    
    # 総減衰係数
    delta_total = delta_rad + delta_vis + delta_th
    
    return delta_rad, delta_vis, delta_th, delta_total


def generate_minnaert_waveform(
    bubble_radius_m: float,
    water_level_m: float = 0.0,
    duration_s: float = 0.1,
    sample_rate_hz: float = 48000.0,
    amplitude: float = 0.01,
    reference_distance_m: float = 1.0,
    medium_density: float = WATER_DENSITY,
    sound_speed: float = SOUND_SPEED_WATER,
    dynamic_viscosity: float = WATER_VISCOSITY,
    thermal_conductivity: float = AIR_THERMAL_CONDUCTIVITY,
    gas_gamma: float = AIR_GAMMA,
    gas_density: float = AIR_DENSITY,
    pressure_density_kg_m3: Optional[float] = None,
) -> Tuple[np.ndarray, np.ndarray, dict]:
    """
    Note: The waveform returned is pressure [Pa] converted from a small radial
    oscillation of the bubble. Use src.fdtd.compute_minnaert_source_scale to
    convert this pressure signal into the discrete additive source term for
    FDTD injection, keeping reference_distance_m and pressure_density_kg_m3 consistent.
    For interface transmission (e.g., water to air), scale the pressure waveform
    by the transmission coefficient and set pressure_density_kg_m3 to the
    propagation medium used by FDTD.
      delta_R(t) = amplitude * R0 * exp(-delta_total * t) * sin(omega * t)
      Q(t) = 4 * pi * R0^2 * d(delta_R)/dt
      p(r,t) = (rho / (4 * pi * r)) * dQ/dt
    amplitude is a dimensionless ratio (delta_R / R0).
    reference_distance_m sets r for the pressure conversion.
    pressure_density_kg_m3 sets rho for the pressure conversion (defaults to medium_density).
    Minnaert共鳴に基づく音源波形を生成
    
    q(t) = A * exp(-δ_total * t) * sin(2π * f_M * t)
    q(t) describes the normalized oscillation before pressure conversion.
    
    Args:
        bubble_radius_m: 気泡半径 [m]
        water_level_m: 水位 [m]
        duration_s: 波形の持続時間 [s]
        sample_rate_hz: サンプリングレート [Hz]
        amplitude: 振幅（正規化前）
    
    Returns:
        (time_array, waveform, parameters):
            - time_array: 時間配列 [s]
            - waveform: 音源波形（放射成分のみ）
            - parameters: 計算パラメータの辞書
    """
    # Minnaert周波数の計算
    if amplitude < 0.0:
        raise ValueError("amplitude must be non-negative")
    if reference_distance_m <= 0.0:
        raise ValueError("reference_distance_m must be positive")
    if medium_density <= 0.0:
        raise ValueError("medium_density must be positive")
    if pressure_density_kg_m3 is None:
        pressure_density = medium_density
    else:
        pressure_density = float(pressure_density_kg_m3)
        if pressure_density <= 0.0:
            raise ValueError("pressure_density_kg_m3 must be positive")

    minnaert_freq = calculate_minnaert_frequency(bubble_radius_m, water_level_m, medium_density=medium_density)
    omega = 2.0 * np.pi * minnaert_freq  # 角周波数 [rad/s]
    
    # 減衰係数の計算
    delta_rad, delta_vis, delta_th, delta_total = calculate_damping_coefficients(
        bubble_radius_m, minnaert_freq,
        medium_density=medium_density,
        sound_speed=sound_speed,
        dynamic_viscosity=dynamic_viscosity,
        thermal_conductivity=thermal_conductivity,
        gas_gamma=gas_gamma,
        gas_density=gas_density,
    )
    
    # 時間配列の生成
    num_samples = int(duration_s * sample_rate_hz)
    time_array = np.arange(num_samples) / sample_rate_hz
    
    # 波形の生成
    # 実装計画 (implementationplan.md:90): q(t) = A e^(-δ_total t) sin(2π f_M t)
    # 注意: FDTDに注入するのは「放射成分のみ」だが、実装計画では総減衰を含む波形を生成
    # 放射成分は音波として放出される部分なので、波形全体が放射される
    # Convert radial oscillation to volume velocity and pressure.
    envelope = np.exp(-delta_total * time_array)
    sin_term = np.sin(omega * time_array)
    cos_term = np.cos(omega * time_array)

    radial_velocity = amplitude * bubble_radius_m * envelope * (
        omega * cos_term - delta_total * sin_term
    )
    radial_accel = amplitude * bubble_radius_m * envelope * (
        -(omega ** 2 - delta_total ** 2) * sin_term - 2.0 * delta_total * omega * cos_term
    )

    volume_velocity = 4.0 * np.pi * (bubble_radius_m ** 2) * radial_velocity
    volume_accel = 4.0 * np.pi * (bubble_radius_m ** 2) * radial_accel

    pressure_waveform = (pressure_density / (4.0 * np.pi * reference_distance_m)) * volume_accel
    
    # 実装計画に従い、波形全体を放射成分として扱う
    waveform_rad = pressure_waveform
    
    # パラメータの保存
    parameters = {
        'bubble_radius_m': bubble_radius_m,
        'water_level_m': water_level_m,
        'minnaert_frequency_hz': minnaert_freq,
        'polytropic_index': calculate_polytropic_index(bubble_radius_m),
        'damping_rad': delta_rad,
        'damping_vis': delta_vis,
        'damping_th': delta_th,
        'damping_total': delta_total,
        'duration_s': duration_s,
        'sample_rate_hz': sample_rate_hz,
        'amplitude_ratio': amplitude,
        'reference_distance_m': reference_distance_m,
        'medium_density_kg_m3': medium_density,
        'medium_sound_speed_m_s': sound_speed,
        'pressure_density_kg_m3': pressure_density,
        'waveform_unit': 'Pa',
        'volume_velocity_peak_m3_s': float(np.max(np.abs(volume_velocity))) if num_samples > 0 else 0.0,
        'volume_accel_peak_m3_s2': float(np.max(np.abs(volume_accel))) if num_samples > 0 else 0.0,
    }
    
    return time_array, waveform_rad, parameters


if __name__ == '__main__':
    # テストケース
    test_cases = [
        (0.5e-3, 0.1),  # 半径0.5mm, 水位0.1m
        (1.0e-3, 0.3),  # 半径1.0mm, 水位0.3m
        (2.0e-3, 0.5),  # 半径2.0mm, 水位0.5m
    ]
    
    print("Task 1.3: Minnaert波形生成 - テストケース")
    print("=" * 60)
    
    for radius_m, water_level_m in test_cases:
        time, waveform, params = generate_minnaert_waveform(radius_m, water_level_m)
        
        print(f"\n気泡半径: {radius_m*1000:.1f} mm, 水位: {water_level_m:.1f} m")
        print(f"  Minnaert周波数: {params['minnaert_frequency_hz']:.1f} Hz")
        print(f"  ポリトロピック指数: {params['polytropic_index']:.3f}")
        print(f"  総減衰係数: {params['damping_total']:.3f} 1/s")
        print(f"  波形長: {len(waveform)} サンプル ({params['duration_s']:.3f} s)")

