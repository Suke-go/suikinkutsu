"""
FDTDソルバーモジュール

Phase 3: FDTDソルバーの実装
- Biot理論による境界フィルタ設計
- 27点IWBスキームのCUDA実装
- 境界条件処理（DIF + IBM）

Phase 4: ソフトソース注入の改善
- Minnaert波形との統合
- 時系列データのストリーミング注入
- 複数音源の同時注入
"""

import math
from typing import Optional


def compute_minnaert_source_scale(
    solver,
    reference_distance_m: float = 1.0,
    waveform_params=None,
    propagation_density_kg_m3: Optional[float] = None,
) -> float:
    """
    Convert a far-field pressure waveform (at reference_distance_m) into
    the additive source term used by the discrete wave equation update.
    Assumes the waveform is pressure [Pa] at reference_distance_m.
    If the pressure is transmitted across an interface (e.g., water -> air),
    apply the transmission coefficient to the waveform and set
    pressure_density_kg_m3 to the propagation medium before calling this.
    If waveform_params (from generate_minnaert_waveform) is provided, its
    reference_distance_m is used and pressure_density_kg_m3 (fallback:
    medium_density_kg_m3) is used for the pressure conversion density.
    propagation_density_kg_m3 lets you scale when the propagation medium
    differs from the waveform's pressure density.
    Scale: dt^2 * c_eff^2 * (4 * pi * r) * (rho_prop / rho_wave) / cell_volume.
    """
    waveform_density = None
    if waveform_params is not None:
        params_reference_distance = waveform_params.get("reference_distance_m")
        if params_reference_distance is not None:
            reference_distance_m = float(params_reference_distance)
        params_density = waveform_params.get("pressure_density_kg_m3")
        if params_density is None:
            params_density = waveform_params.get("medium_density_kg_m3")
        if params_density is not None:
            waveform_density = float(params_density)
            if waveform_density <= 0.0:
                raise ValueError("pressure_density_kg_m3 must be positive")

    if propagation_density_kg_m3 is not None and float(propagation_density_kg_m3) <= 0.0:
        raise ValueError("propagation_density_kg_m3 must be positive")

    if reference_distance_m <= 0.0:
        raise ValueError("reference_distance_m must be positive")

    dx, dy, dz = solver.get_grid_spacing()
    dt = solver.get_time_step()
    sound_speed = solver.get_sound_speed()
    effective_sound_speed = sound_speed
    if hasattr(solver, "get_effective_sound_speed"):
        try:
            effective_sound_speed = solver.get_effective_sound_speed()
        except Exception:
            effective_sound_speed = sound_speed

    if dx <= 0.0 or dy <= 0.0 or dz <= 0.0 or dt <= 0.0 or effective_sound_speed <= 0.0:
        raise ValueError("Solver parameters must be positive")

    if propagation_density_kg_m3 is None:
        propagation_density = waveform_density
    else:
        propagation_density = float(propagation_density_kg_m3)
    if propagation_density is None:
        propagation_density = 1.0

    density_ratio = 1.0
    if waveform_density is not None:
        density_ratio = propagation_density / waveform_density

    cell_volume = dx * dy * dz
    return (
        (dt * dt)
        * (effective_sound_speed * effective_sound_speed)
        * (4.0 * math.pi * reference_distance_m)
        * density_ratio
        / cell_volume
    )


def inject_minnaert_source(
    solver,
    waveform,
    position,
    time_index,
    reference_distance_m: float = 1.0,
    source_scale = None,
    waveform_params=None,
):
    """
    Waveform should be a pressure signal in Pa (see src/physics/minnaert_source.py).
    The injected value is treated as the additive source term at the source cell.
    Provide waveform_params (from generate_minnaert_waveform) to keep the
    reference distance and medium consistent with the pressure waveform.
    Phase 1のMinnaert波形をFDTDソルバーにソフトソースとして注入
    
    Args:
        solver: FDTDSolverインスタンス
        waveform: Minnaert波形データ（1次元NumPy配列）
        position: ソース位置 (x, y, z) タプル
        time_index: 現在のサンプルインデックス
    
    Note:
        update()の後に呼び出す必要があります。
        使用方法:
        1. solver.update()
        2. inject_minnaert_source(solver, waveform, position, time_index)
    """
    x, y, z = position
    if time_index < len(waveform):
        if source_scale is None:
            source_scale = compute_minnaert_source_scale(
                solver,
                reference_distance_m=reference_distance_m,
                waveform_params=waveform_params,
            )
        source_value = float(waveform[time_index]) * source_scale
        solver.inject_source(x, y, z, source_value)


