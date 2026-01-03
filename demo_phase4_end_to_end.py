"""
Phase 4 End-to-End Integration Demo

A complete demo script that integrates Phases 1-4.
Demonstrates the full workflow from droplet impact to audio output.
"""

import numpy as np
import sys
import os
import time
import argparse
from scipy.io import wavfile
from scipy.signal import butter, bilinear_zpk, zpk2sos, sosfilt, lfilter

# Configure CUDA runtime PATH
cuda_paths = [
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v11.8\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.0\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.1\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.2\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.3\bin",
    r"C:\Program Files\NVIDIA GPU Computing Toolkit\CUDA\v12.4\bin",
]

if "CUDA_PATH" in os.environ:
    cuda_bin = os.path.join(os.environ["CUDA_PATH"], "bin")
    if cuda_bin not in cuda_paths:
        cuda_paths.insert(0, cuda_bin)

for cuda_bin in cuda_paths:
    if os.path.exists(cuda_bin):
        if sys.platform == "win32":
            if hasattr(os, "add_dll_directory"):
                os.add_dll_directory(cuda_bin)
            current_path = os.environ.get("PATH", "")
            if cuda_bin not in current_path:
                os.environ["PATH"] = cuda_bin + os.pathsep + current_path
        break

# Add build directory to Python path
build_dir = os.path.join(os.path.dirname(__file__), "build", "Release")
if os.path.exists(build_dir):
    sys.path.insert(0, build_dir)

# Phase 1 modules
from src.physics.minnaert_source import (
    calculate_pressure_transmission_coefficient,
    calculate_pressure_transmission_coefficient_spherical,
    generate_minnaert_waveform,
)
from src.fdtd import compute_minnaert_source_scale
from src.fdtd.biot_filter_design import get_default_ceramic_params, design_impedance_filter

# Phase 2 modules
try:
    import geometry_module
    GEOMETRY_AVAILABLE = True
except ImportError as e:
    print(f"Warning: geometry_module not available: {e}")
    GEOMETRY_AVAILABLE = False

# Phase 3 modules
try:
    import fdtd_module
    FDTD_AVAILABLE = True
except ImportError as e:
    print(f"Error: fdtd_module not available: {e}")
    FDTD_AVAILABLE = False
    sys.exit(1)

# Phase 4 modules
try:
    import audio_module
    AUDIO_AVAILABLE = True
except ImportError as e:
    print(f"Warning: audio_module not available: {e}")
    AUDIO_AVAILABLE = False


def _write_listener_wav(output_path, sample_rate_hz, listener_pressures, normalize=True, volume=0.8):
    listener_pressures = np.asarray(listener_pressures, dtype=np.float32)
    if listener_pressures.size == 0:
        raise ValueError("listener_pressures is empty")

    if not np.all(np.isfinite(listener_pressures)):
        print("Warning: Non-finite samples detected; replacing with zeros for WAV output")
        listener_pressures = np.nan_to_num(listener_pressures, nan=0.0, posinf=0.0, neginf=0.0)

    if normalize:
        max_abs = np.max(np.abs(listener_pressures))
        if max_abs > 0:
            listener_pressures = listener_pressures / max_abs * volume

    listener_pressures = np.clip(listener_pressures, -1.0, 1.0)
    wav_data = np.int16(listener_pressures * 32767)

    output_dir = os.path.dirname(output_path)
    if output_dir:
        os.makedirs(output_dir, exist_ok=True)

    wavfile.write(output_path, int(sample_rate_hz), wav_data)


def _resample_waveform_to_rate(waveform, src_rate_hz, dst_rate_hz):
    waveform = np.asarray(waveform, dtype=np.float32)
    if waveform.size <= 1:
        return waveform
    if src_rate_hz <= 0.0 or dst_rate_hz <= 0.0:
        raise ValueError("sample rates must be positive")
    if np.isclose(src_rate_hz, dst_rate_hz, rtol=1e-6, atol=0.0):
        return waveform

    duration_s = (waveform.size - 1) / float(src_rate_hz)
    new_count = int(round(duration_s * dst_rate_hz)) + 1
    old_t = np.arange(waveform.size, dtype=np.float32) / float(src_rate_hz)
    new_t = np.arange(new_count, dtype=np.float32) / float(dst_rate_hz)
    return np.interp(new_t, old_t, waveform).astype(np.float32)


def _diff_source_signal(waveform, sample_rate_hz):
    waveform = np.asarray(waveform, dtype=np.float32)
    if waveform.size <= 1:
        return waveform
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be positive")
    b = (2.0 * sample_rate_hz) * np.array([1.0, -1.0], dtype=np.float64)
    a = np.array([1.0, 1.0], dtype=np.float64)
    return lfilter(b, a, waveform).astype(np.float32)


def _integrate_with_highpass(signal, sample_rate_hz, fcut_hz=10.0, order=4):
    signal = np.asarray(signal, dtype=np.float32)
    if signal.size <= 1:
        return signal
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be positive")
    if order <= 0:
        raise ValueError("order must be positive")
    if fcut_hz <= 0.0:
        b = (1.0 / (2.0 * sample_rate_hz)) * np.array([1.0, 1.0], dtype=np.float64)
        a = np.array([1.0, -1.0], dtype=np.float64)
        return lfilter(b, a, signal).astype(np.float32)

    z, p, k = butter(order, fcut_hz * 2.0 * np.pi, btype="high", analog=True, output="zpk")
    if z.size > 0:
        z = z[1:]
    zd, pd, kd = bilinear_zpk(z, p, k, sample_rate_hz)
    sos = zpk2sos(zd, pd, kd)
    return sosfilt(sos, signal).astype(np.float32)


def _compute_stable_dt(
    dx,
    sound_speed,
    coeff_a=0.5,
    coeff_b=0.25,
    coeff_c=0.125,
    safety=0.95,
):
    # Mirror the IWB stability limit used in the CUDA solver (see cuda_iwb_solver.cu).
    if dx <= 0.0:
        raise ValueError("dx must be positive")
    if sound_speed <= 0.0:
        raise ValueError("sound_speed must be positive")
    if safety <= 0.0 or safety > 1.0:
        raise ValueError("safety must be in (0, 1]")

    stencil_scale = coeff_a + 4.0 * coeff_b + 4.0 * coeff_c
    stencil_max = 6.0 * coeff_a + 12.0 * coeff_b + 8.0 * coeff_c
    if stencil_scale <= 0.0 or stencil_max <= 0.0:
        raise ValueError("Invalid IWB coefficients")

    dt_max = (dx / sound_speed) * np.sqrt(stencil_scale / stencil_max)
    return dt_max * safety


def _design_absorbing_boundary_filter(boundary_absorption):
    boundary_absorption = float(boundary_absorption)
    if boundary_absorption <= 0.0:
        return None, None, 0, 1.0
    if boundary_absorption > 1.0:
        raise ValueError("boundary_absorption must be in [0, 1]")
    reflection = float(np.sqrt(max(0.0, 1.0 - boundary_absorption)))
    filter_b = np.array([reflection, 0.0], dtype=np.float32)
    filter_a = np.array([1.0, 0.0], dtype=np.float32)
    return filter_b, filter_a, 1, reflection


def _design_biot_boundary_filter(
    sample_rate_hz,
    filter_order,
    fmin_hz,
    fmax_hz,
    num_frequencies,
    optimization_method,
):
    sample_rate_hz = float(sample_rate_hz)
    if sample_rate_hz <= 0.0:
        raise ValueError("sample_rate_hz must be positive")
    filter_order = int(filter_order)
    if filter_order < 1:
        raise ValueError("biot_filter_order must be >= 1")
    fmin_hz = float(fmin_hz)
    fmax_hz = float(fmax_hz)
    if fmin_hz <= 0.0 or fmax_hz <= 0.0:
        raise ValueError("biot_fmin_hz and biot_fmax_hz must be positive")
    if fmax_hz <= fmin_hz:
        raise ValueError("biot_fmax_hz must be greater than biot_fmin_hz")
    num_frequencies = int(num_frequencies)
    if num_frequencies < 16:
        raise ValueError("biot_num_frequencies must be >= 16")

    nyquist = 0.5 * sample_rate_hz
    if fmax_hz >= nyquist:
        fmax_hz = nyquist * 0.95
        if fmax_hz <= fmin_hz:
            raise ValueError("biot_fmax_hz must be less than Nyquist")

    ceramic_params = get_default_ceramic_params()
    filter_b, filter_a, info = design_impedance_filter(
        ceramic_params,
        filter_order=filter_order,
        frequency_range=(fmin_hz, fmax_hz),
        num_frequencies=num_frequencies,
        sample_rate=sample_rate_hz,
        optimization_method=optimization_method,
    )
    filter_b = np.asarray(filter_b, dtype=np.float32)
    filter_a = np.asarray(filter_a, dtype=np.float32)
    return filter_b, filter_a, filter_order, info, (fmin_hz, fmax_hz)


def _grid_index_from_world(position_xyz, origin_xyz, spacing_xyz):
    position_xyz = np.asarray(position_xyz, dtype=np.float64)
    origin_xyz = np.asarray(origin_xyz, dtype=np.float64)
    spacing_xyz = np.asarray(spacing_xyz, dtype=np.float64)
    if np.any(spacing_xyz <= 0.0):
        raise ValueError("grid spacing must be positive")
    rel = (position_xyz - origin_xyz) / spacing_xyz
    idx = np.rint(rel).astype(int)
    return tuple(int(v) for v in idx.tolist())


def _validate_grid_index(idx, grid_shape, label):
    x, y, z = idx
    nx, ny, nz = grid_shape
    if x < 1 or x >= nx - 1 or y < 1 or y >= ny - 1 or z < 1 or z >= nz - 1:
        raise ValueError(f"{label} position {idx} is outside the interior grid")


def _get_trilinear_source_targets(
    position_xyz,
    origin_xyz,
    spacing_xyz,
    grid_shape,
    min_weight=1e-8,
):
    position_xyz = np.asarray(position_xyz, dtype=np.float64)
    origin_xyz = np.asarray(origin_xyz, dtype=np.float64)
    spacing_xyz = np.asarray(spacing_xyz, dtype=np.float64)
    if np.any(spacing_xyz <= 0.0):
        raise ValueError("grid spacing must be positive")

    rel = (position_xyz - origin_xyz) / spacing_xyz
    ix = int(np.ceil(rel[0]))
    iy = int(np.ceil(rel[1]))
    iz = int(np.ceil(rel[2]))
    nx, ny, nz = grid_shape

    if ix < 1 or ix > nx - 2 or iy < 1 or iy > ny - 2 or iz < 1 or iz > nz - 2:
        raise ValueError(f"Source position {position_xyz.tolist()} too close to boundary")

    alpha_x = float(np.clip(ix - rel[0], 0.0, 1.0))
    alpha_y = float(np.clip(iy - rel[1], 0.0, 1.0))
    alpha_z = float(np.clip(iz - rel[2], 0.0, 1.0))

    offsets = [
        (0, 0, 0),
        (-1, 0, 0),
        (0, -1, 0),
        (0, 0, -1),
        (-1, -1, 0),
        (-1, 0, -1),
        (0, -1, -1),
        (-1, -1, -1),
    ]

    targets = []
    for dx, dy, dz in offsets:
        wx = (1.0 - alpha_x) if dx == 0 else alpha_x
        wy = (1.0 - alpha_y) if dy == 0 else alpha_y
        wz = (1.0 - alpha_z) if dz == 0 else alpha_z
        weight = wx * wy * wz
        if weight <= min_weight:
            continue
        x = ix + dx
        y = iy + dy
        z = iz + dz
        _validate_grid_index((x, y, z), grid_shape, "Source")
        targets.append(((x, y, z), float(weight)))

    if not targets:
        raise ValueError("No valid trilinear targets were produced for source")

    total_weight = sum(w for _, w in targets)
    if total_weight <= 0.0:
        raise ValueError("Trilinear weights are invalid (sum <= 0)")

    targets = [(pos, w / total_weight) for pos, w in targets]
    return targets


def _build_drop_specs(
    drops_spec,
    drop_count,
    drop_radius_min_mm,
    drop_radius_max_mm,
    drop_depth_m,
):
    if drops_spec:
        drops = []
        for entry in drops_spec.split(","):
            entry = entry.strip()
            if not entry:
                continue
            parts = entry.split(":")
            if len(parts) != 2:
                raise ValueError(
                    "Invalid --drops entry. Use radius_m:depth_m, separated by commas."
                )
            radius_m = float(parts[0])
            depth_m = float(parts[1])
            if radius_m <= 0.0 or depth_m <= 0.0:
                raise ValueError("Drop radius/depth must be positive")
            drops.append((radius_m, depth_m))
        if not drops:
            raise ValueError("No valid drops specified in --drops")
        return drops

    if drop_count <= 0:
        raise ValueError("--drop-count must be positive")
    if drop_radius_min_mm <= 0.0 or drop_radius_max_mm <= 0.0:
        raise ValueError("Drop radius must be positive")
    if drop_radius_min_mm > drop_radius_max_mm:
        raise ValueError("--drop-radius-min-mm must be <= --drop-radius-max-mm")
    if drop_depth_m <= 0.0:
        raise ValueError("Drop depth must be positive")

    if drop_count == 1:
        radii_mm = np.array([(drop_radius_min_mm + drop_radius_max_mm) * 0.5], dtype=np.float64)
    else:
        radii_mm = np.linspace(drop_radius_min_mm, drop_radius_max_mm, drop_count)
    return [(float(r_mm) * 1e-3, float(drop_depth_m)) for r_mm in radii_mm]


def _build_drop_schedule(drop_count, drop_interval_s, drop_jitter_s, drop_jitter_seed):
    if drop_count <= 0:
        return np.zeros(0, dtype=np.float64)
    if drop_interval_s < 0.0:
        raise ValueError("drop_interval_s must be non-negative")
    if drop_jitter_s < 0.0:
        raise ValueError("drop_jitter_s must be non-negative")
    offsets = np.arange(drop_count, dtype=np.float64) * float(drop_interval_s)
    if drop_jitter_s > 0.0:
        rng = np.random.default_rng(drop_jitter_seed)
        offsets += rng.uniform(-drop_jitter_s, drop_jitter_s, size=drop_count)
        offsets = np.maximum(offsets, 0.0)
    return offsets


def demo_complete_system(
    enable_audio=False,
    output_wav_path=None,
    normalize_audio=True,
    volume=0.8,
    air_absorption_db_per_m_at_1khz=0.01,
    cfl_safety=0.9,
    boundary_model="biot",
    boundary_absorption=0.5,
    biot_filter_order=2,
    biot_fmin_hz=100.0,
    biot_fmax_hz=10000.0,
    biot_num_frequencies=128,
    biot_optimization_method="L-BFGS-B",
    global_damping=0.0,
    grid_size=64,
    grid_spacing=0.01,
    diff_source=True,
    diff_source_highpass_hz=10.0,
    diff_source_order=4,
    source_scale=1.0,
    auto_source_scale=True,
    tail_seconds=1.0,
    drops_spec=None,
    drop_count=3,
    drop_radius_min_mm=1.0,
    drop_radius_max_mm=2.0,
    drop_depth_m=0.05,
    drop_interval_s=0.05,
    drop_jitter_s=0.0,
    drop_jitter_seed=0,
):
    """Complete integration demo: droplet to audio output."""
    print("=" * 60)
    print("Phase 4: End-to-End Integration Demo")
    print("=" * 60)

    if not FDTD_AVAILABLE:
        print("Error: FDTD module not available")
        return
    if cfl_safety <= 0.0 or cfl_safety > 1.0:
        raise ValueError("cfl_safety must be in (0, 1]")
    boundary_model = str(boundary_model).strip().lower()
    if boundary_model not in {"rigid", "simple", "biot"}:
        raise ValueError("boundary_model must be one of: rigid, simple, biot")
    if boundary_model == "simple":
        if boundary_absorption < 0.0 or boundary_absorption > 1.0:
            raise ValueError("boundary_absorption must be in [0, 1]")
    if boundary_model == "biot":
        if biot_filter_order < 1:
            raise ValueError("biot_filter_order must be >= 1")
        if biot_fmin_hz <= 0.0 or biot_fmax_hz <= 0.0:
            raise ValueError("biot_fmin_hz and biot_fmax_hz must be positive")
        if biot_fmax_hz <= biot_fmin_hz:
            raise ValueError("biot_fmax_hz must be greater than biot_fmin_hz")
        if biot_num_frequencies < 16:
            raise ValueError("biot_num_frequencies must be >= 16")
    if global_damping < 0.0:
        raise ValueError("global_damping must be non-negative")
    if int(grid_size) < 8:
        raise ValueError("grid_size must be >= 8")
    if grid_spacing <= 0.0:
        raise ValueError("grid_spacing must be positive")
    if drop_interval_s < 0.0:
        raise ValueError("drop_interval_s must be non-negative")
    if drop_jitter_s < 0.0:
        raise ValueError("drop_jitter_s must be non-negative")

    target_output_rate_hz = 48000.0
    source_sample_rate_hz = target_output_rate_hz
    air_density = 1.204
    air_sound_speed = 343.0
    water_density = 998.2
    water_sound_speed = 1482.0
    water_viscosity = 1.002e-3
    plane_transmission_coeff = calculate_pressure_transmission_coefficient(
        incident_density_kg_m3=water_density,
        incident_sound_speed_m_s=water_sound_speed,
        transmitted_density_kg_m3=air_density,
        transmitted_sound_speed_m_s=air_sound_speed,
    )

    nx = ny = nz = int(grid_size)
    dx = dy = dz = float(grid_spacing)
    grid_size_vec = np.array([nx, ny, nz], dtype=np.int32)
    grid_spacing_vec = np.array([dx, dy, dz], dtype=np.float64)
    grid_origin = -np.array([nx // 2, ny // 2, nz // 2], dtype=np.float64) * grid_spacing_vec

    z_coords = grid_origin[2] + np.arange(nz) * grid_spacing_vec[2]
    water_surface_z = 0.0
    water_surface_k = int(np.argmin(np.abs(z_coords - water_surface_z)))
    if water_surface_k < 1 or water_surface_k >= nz - 2:
        raise ValueError("water_surface_z is outside the valid grid interior")
    source_k = water_surface_k + 1

    # 1. Phase 1: Generate Minnaert waveforms for multiple drops
    print("\n[Phase 1] Generating Minnaert waveforms...")
    drops = _build_drop_specs(
        drops_spec=drops_spec,
        drop_count=drop_count,
        drop_radius_min_mm=drop_radius_min_mm,
        drop_radius_max_mm=drop_radius_max_mm,
        drop_depth_m=drop_depth_m,
    )
    drop_offsets_s = _build_drop_schedule(
        drop_count=len(drops),
        drop_interval_s=drop_interval_s,
        drop_jitter_s=drop_jitter_s,
        drop_jitter_seed=drop_jitter_seed,
    )
    if drop_offsets_s.size > 1:
        print(
            "  Drop timing: "
            f"interval={drop_interval_s:.3f}s, jitter={drop_jitter_s:.3f}s, "
            f"span={drop_offsets_s.max():.3f}s"
        )

    waveforms = []
    waveform_params = []
    for i, (bubble_radius_m, water_level_m) in enumerate(drops):
        if water_level_m <= 0.0:
            raise ValueError("water_level_m must be positive (bubble depth below surface)")
        if water_level_m < bubble_radius_m:
            raise ValueError("water_level_m must be >= bubble_radius_m (fully submerged bubble)")
        interface_distance_m = water_level_m

        _, waveform, params = generate_minnaert_waveform(
            bubble_radius_m=bubble_radius_m,
            water_level_m=water_level_m,
            duration_s=0.01,
            sample_rate_hz=source_sample_rate_hz,
            medium_density=water_density,
            sound_speed=water_sound_speed,
            dynamic_viscosity=water_viscosity,
            pressure_density_kg_m3=water_density,
            reference_distance_m=interface_distance_m,
        )
        transmission_coeff = calculate_pressure_transmission_coefficient_spherical(
            incident_density_kg_m3=water_density,
            incident_sound_speed_m_s=water_sound_speed,
            transmitted_density_kg_m3=air_density,
            transmitted_sound_speed_m_s=air_sound_speed,
            frequency_hz=params["minnaert_frequency_hz"],
            incident_distance_m=interface_distance_m,
            use_phase=False,
        )
        waveform = waveform * transmission_coeff
        params = dict(params)
        params["pressure_density_kg_m3"] = air_density
        params["pressure_transmission_coefficient"] = float(transmission_coeff)
        params["pressure_transmission_model"] = "spherical"
        params["pressure_transmission_distance_m"] = interface_distance_m
        params["plane_transmission_coefficient"] = plane_transmission_coeff
        params["incident_density_kg_m3"] = water_density
        params["incident_sound_speed_m_s"] = water_sound_speed
        params["transmitted_density_kg_m3"] = air_density
        params["transmitted_sound_speed_m_s"] = air_sound_speed
        waveforms.append(waveform)
        waveform_params.append(params)
        minnaert_freq = params["minnaert_frequency_hz"]
        print(
            f"  Drop {i + 1}: bubble radius {bubble_radius_m * 1000:.1f} mm, "
            f"Minnaert freq = {minnaert_freq:.1f} Hz"
        )

    medium_density = waveform_params[0]["medium_density_kg_m3"]
    pressure_density = waveform_params[0]["pressure_density_kg_m3"]
    waveform_sample_rate_hz = float(
        waveform_params[0].get("sample_rate_hz", source_sample_rate_hz)
    )
    for params in waveform_params[1:]:
        if not np.isclose(params["medium_density_kg_m3"], medium_density):
            raise ValueError("medium_density_kg_m3 mismatch across Minnaert waveforms")
        if not np.isclose(params["pressure_density_kg_m3"], pressure_density):
            raise ValueError("pressure_density_kg_m3 mismatch across Minnaert waveforms")
        if not np.isclose(params.get("sample_rate_hz", waveform_sample_rate_hz), waveform_sample_rate_hz):
            raise ValueError("sample_rate_hz mismatch across Minnaert waveforms")

    # 2. Phase 2: Generate geometry (sphere SDF)
    print("\n[Phase 2] Generating geometry (sphere SDF)...")

    if not GEOMETRY_AVAILABLE:
        raise RuntimeError(
            "geometry_module is required for a physically valid cavity boundary. "
            "Build the geometry module before running this demo."
        )

    center = np.array([0.0, 0.0, 0.0])
    radius = 0.15

    sdf_grid = geometry_module.generate_sphere_sdf(
        center, radius, grid_size_vec, grid_spacing_vec, grid_origin
    )

    boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
        sdf_grid, grid_size_vec, grid_spacing_vec
    )
    boundary_mask = np.asarray(boundary_mask, dtype=bool)
    normal_vectors = np.asarray(normal_vectors, dtype=np.float32)
    sdf_grid = np.asarray(sdf_grid, dtype=np.float32)
    boundary_mask &= sdf_grid < 0.0

    num_boundary = int(np.sum(boundary_mask))
    print(f"  Boundary nodes: {num_boundary}")

    # 3. Phase 3: Initialize FDTD solver and boundary conditions
    print("\n[Phase 3] Initializing FDTD solver...")

    dt = _compute_stable_dt(dx, air_sound_speed, safety=cfl_safety)
    fdtd_sample_rate_hz = 1.0 / dt
    if not np.isclose(waveform_sample_rate_hz, fdtd_sample_rate_hz, rtol=1e-6, atol=0.0):
        print(
            f"  Warning: waveform sample rate ({waveform_sample_rate_hz:.1f} Hz) "
            f"does not match FDTD dt ({fdtd_sample_rate_hz:.1f} Hz); "
            "resampling waveforms to match the solver time step."
        )
        waveforms = [
            _resample_waveform_to_rate(w, waveform_sample_rate_hz, fdtd_sample_rate_hz)
            for w in waveforms
        ]
        waveform_sample_rate_hz = fdtd_sample_rate_hz

    if diff_source:
        waveforms = [_diff_source_signal(w, fdtd_sample_rate_hz) for w in waveforms]
        print("  diff_source enabled: suppresses DC drift in single precision")

    solver = fdtd_module.FDTDSolver(nx, ny, nz, dx, dy, dz, dt, air_sound_speed)
    if global_damping > 0.0:
        solver.set_global_damping(global_damping)
        print(f"  Global damping: sigma={global_damping:.3f} 1/s")
    print(
        f"  FDTD sample rate: {fdtd_sample_rate_hz:.1f} Hz "
        f"(output {target_output_rate_hz:.1f} Hz)"
    )
    if air_absorption_db_per_m_at_1khz < 0.0:
        raise ValueError("air_absorption_db_per_m_at_1khz must be non-negative")
    ref_freq_hz = 1000.0
    alpha_ref_np_per_m = air_absorption_db_per_m_at_1khz * np.log(10.0) / 20.0
    air_diffusivity = 0.0
    if alpha_ref_np_per_m > 0.0:
        air_diffusivity = (
            alpha_ref_np_per_m
            * (air_sound_speed ** 3)
            / (2.0 * (np.pi ** 2) * (ref_freq_hz ** 2))
        )
    solver.set_sound_diffusivity(air_diffusivity)
    print(
        f"  Frequency-dependent damping: alpha(1kHz)={air_absorption_db_per_m_at_1khz:.3f} dB/m "
        f"(diffusivity={air_diffusivity:.3e} m^2/s)"
    )
    print(f"  Grid size: {nx} x {ny} x {nz}")
    print(f"  Grid spacing: {dx:.4f} m")
    print(f"  Time step: {dt * 1e6:.2f} us")
    print(f"  CFL safety factor: {cfl_safety:.3f} (CFL={air_sound_speed * dt / dx:.3f})")

    use_boundary = True
    boundary_mask_3d = boundary_mask.reshape(nz, ny, nx)
    normal_vectors_4d = normal_vectors.reshape(nz, ny, nx, 3)
    sdf_grid_3d = sdf_grid.reshape(nz, ny, nx)

    water_mask_3d = np.zeros((nz, ny, nx), dtype=bool)
    water_mask_3d[water_surface_k, :, :] = True
    water_mask_3d &= ~boundary_mask_3d

    if np.any(water_mask_3d):
        normal_vectors_4d = normal_vectors_4d.copy()
        water_normal = np.array([0.0, 0.0, 1.0], dtype=normal_vectors_4d.dtype)
        normal_vectors_4d[water_mask_3d] = water_normal

    filter_b = None
    filter_a = None
    filter_order = 0
    reflection = None
    biot_info = None
    biot_range = None

    if boundary_model == "rigid":
        use_dif = False
        use_rigid = bool(np.any(boundary_mask_3d))
    elif boundary_model == "simple":
        filter_b, filter_a, filter_order, reflection = _design_absorbing_boundary_filter(
            boundary_absorption
        )
        use_dif = filter_order > 0
        use_rigid = bool(np.any(boundary_mask_3d)) and not use_dif
    else:
        filter_b, filter_a, filter_order, biot_info, biot_range = _design_biot_boundary_filter(
            fdtd_sample_rate_hz,
            biot_filter_order,
            biot_fmin_hz,
            biot_fmax_hz,
            biot_num_frequencies,
            biot_optimization_method,
        )
        use_dif = True
        use_rigid = False
    solver.set_boundary_conditions(
        boundary_mask=boundary_mask_3d,
        water_mask=water_mask_3d,
        normal_vectors=normal_vectors_4d,
        sdf_grid=sdf_grid_3d,
        filter_b=filter_b,
        filter_a=filter_a,
        filter_order=filter_order,
        use_dif=use_dif,
        use_ibm=False,
        use_rigid=use_rigid,
    )
    if boundary_model == "biot":
        fmin_hz, fmax_hz = biot_range
        print(
            "  Boundary model: biot (ceramic) "
            f"order={filter_order}, f=[{fmin_hz:.1f}, {fmax_hz:.1f}] Hz, "
            f"points={biot_num_frequencies}, method={biot_optimization_method}"
        )
        if biot_info is not None:
            mse_db = biot_info.get("mse_db")
            stable = biot_info.get("is_stable")
            success = biot_info.get("optimization_success")
            if mse_db is not None:
                print(f"  Biot fit MSE: {mse_db:.2f} dB, stable={stable}, success={success}")
            if not stable or not success:
                print("  Warning: biot fit did not converge cleanly; passivity clamp will apply.")
    elif use_dif:
        print(
            "  Boundary model: simple absorption (ceramic) "
            f"absorption={boundary_absorption:.2f}, reflection~{reflection:.3f}"
        )
    else:
        print("  Boundary model: rigid (ceramic)")
    print(f"  Water surface rigid boundary set (k={water_surface_k})")

    cavity_center_idx = np.unravel_index(np.argmin(sdf_grid_3d), sdf_grid_3d.shape)
    cavity_center_world = grid_origin + np.array(
        [cavity_center_idx[2], cavity_center_idx[1], cavity_center_idx[0]]
    ) * grid_spacing
    source_z = z_coords[source_k]

    if len(waveforms) == 1:
        x_offsets = [0.0]
    else:
        x_offsets = np.linspace(-0.03, 0.03, len(waveforms))

    source_targets = []
    for offset_x in x_offsets:
        world_pos = np.array(
            [
                cavity_center_world[0] + float(offset_x),
                cavity_center_world[1],
                source_z,
            ]
        )
        targets = _get_trilinear_source_targets(
            world_pos, grid_origin, grid_spacing, (nx, ny, nz)
        )
        for (x, y, z), _ in targets:
            if boundary_mask_3d[z, y, x]:
                raise ValueError("Source position overlaps ceramic boundary")
            if sdf_grid_3d[z, y, x] >= 0.0:
                raise ValueError("Source position is outside the cavity (SDF >= 0)")
        source_targets.append(targets)

    if source_scale <= 0.0:
        raise ValueError("source_scale must be positive")

    scale_factor = float(source_scale)
    if auto_source_scale and len(waveforms) > 1:
        scale_factor /= np.sqrt(len(waveforms))
        print(f"  Source scale: {scale_factor:.4f} (auto 1/sqrt(N))")
    elif not np.isclose(scale_factor, 1.0):
        print(f"  Source scale: {scale_factor:.4f}")

    source_scales = [
        compute_minnaert_source_scale(
            solver,
            waveform_params=params,
            propagation_density_kg_m3=air_density,
        ) * scale_factor
        for params in waveform_params
    ]

    pressure = np.zeros((nz, ny, nx), dtype=np.float32)
    solver.set_pressure(pressure)

    # 4. Phase 4: Offline WAV capture (PortAudio optional)
    print("\n[Phase 4] Offline WAV capture (PortAudio optional)...")

    listener_world = np.array(
        [
            cavity_center_world[0],
            cavity_center_world[1],
            max(water_surface_z + 0.08, cavity_center_world[2] + 0.02),
        ]
    )
    listener_x, listener_y, listener_z = _grid_index_from_world(
        listener_world, grid_origin, grid_spacing
    )
    _validate_grid_index((listener_x, listener_y, listener_z), (nx, ny, nz), "Listener")
    if boundary_mask_3d[listener_z, listener_y, listener_x]:
        raise ValueError("Listener position overlaps ceramic boundary")
    if sdf_grid_3d[listener_z, listener_y, listener_x] >= 0.0:
        raise ValueError("Listener position is outside the cavity (SDF >= 0)")

    audio_stream = None
    if enable_audio:
        if not np.isclose(fdtd_sample_rate_hz, target_output_rate_hz, rtol=1e-6, atol=0.0):
            print(
                "  Warning: PortAudio output disabled because FDTD sample rate "
                f"({fdtd_sample_rate_hz:.1f} Hz) != {target_output_rate_hz:.1f} Hz."
            )
        elif AUDIO_AVAILABLE:
            audio_stream = audio_module.AudioStream(
                sample_rate=int(fdtd_sample_rate_hz),
                frames_per_buffer=256,
            )
            audio_stream.set_listener_position(listener_x, listener_y, listener_z)

            pressure_ptr_handle = solver.get_current_pressure_ptr_handle()
            audio_stream.register_pressure_field_ptr_handle(pressure_ptr_handle, nx, ny, nz)

            if audio_stream.start():
                print(f"  Listener position: ({listener_x}, {listener_y}, {listener_z})")
            else:
                print("  Warning: AudioStream failed to start (PortAudio/device issue)")
        else:
            print("  AudioStream requested but not available (PortAudio not installed)")
    else:
        print("  Audio output disabled (use --enable-audio to start PortAudio)")

    # 5. Main loop: FDTD update + source injection + listener capture
    print("\n[Run] Starting FDTD simulation...")

    if tail_seconds < 0.0:
        raise ValueError("tail_seconds must be non-negative")
    tail_steps = int(round(tail_seconds * fdtd_sample_rate_hz))
    drop_offsets_steps = np.rint(drop_offsets_s * fdtd_sample_rate_hz).astype(np.int64)
    source_steps = max(
        int(offset) + len(waveform)
        for waveform, offset in zip(waveforms, drop_offsets_steps)
    )
    num_steps = source_steps + max(0, tail_steps)
    listener_pressures = np.zeros(num_steps, dtype=np.float32)

    start_time = time.time()
    for time_step in range(num_steps):
        if use_boundary:
            solver.update(apply_boundary=False)
        else:
            solver.update()

        for waveform, targets, scale, offset in zip(
            waveforms, source_targets, source_scales, drop_offsets_steps
        ):
            local_step = time_step - int(offset)
            if 0 <= local_step < len(waveform):
                source_value = float(waveform[local_step]) * scale
                for (x, y, z), weight in targets:
                    solver.inject_source(x, y, z, source_value * weight)

        if use_boundary:
            solver.apply_boundary_conditions()

        listener_pressure = solver.get_pressure_at_position(listener_x, listener_y, listener_z)
        listener_pressures[time_step] = listener_pressure

        if audio_stream and audio_stream.is_active():
            audio_stream.push_pressure_sample(listener_pressure)

        if not np.isfinite(listener_pressure):
            print(f"  Warning: non-finite pressure at step {time_step + 1}; aborting")
            listener_pressures = listener_pressures[: time_step + 1]
            break

        if (time_step + 1) % 50 == 0:
            print(f"  Step {time_step + 1}/{num_steps} complete")

    elapsed_time = time.time() - start_time
    print(f"\nSimulation complete (elapsed: {elapsed_time:.2f} s)")

    # 6. Results and validation
    print("\n[Results] Listener pressure waveform:")
    listener_pressures_array = np.asarray(listener_pressures, dtype=np.float32)
    output_pressures = listener_pressures_array
    output_sample_rate_hz = fdtd_sample_rate_hz

    if diff_source:
        output_pressures = _integrate_with_highpass(
            output_pressures,
            fdtd_sample_rate_hz,
            fcut_hz=diff_source_highpass_hz,
            order=diff_source_order,
        )

    if not np.isclose(fdtd_sample_rate_hz, target_output_rate_hz, rtol=1e-6, atol=0.0):
        output_pressures = _resample_waveform_to_rate(
            output_pressures,
            fdtd_sample_rate_hz,
            target_output_rate_hz,
        )
        output_sample_rate_hz = target_output_rate_hz

    if np.any(~np.isfinite(output_pressures)):
        print("  Warning: non-finite samples detected in output")
    safe_pressures = np.nan_to_num(output_pressures, nan=0.0, posinf=0.0, neginf=0.0)

    max_pressure = float(np.max(np.abs(safe_pressures)))
    rms_pressure = float(np.sqrt(np.mean(safe_pressures.astype(np.float64) ** 2)))

    print(f"  Max pressure: {max_pressure:.6f} Pa")
    print(f"  RMS pressure: {rms_pressure:.6f} Pa")
    print(f"  Non-zero samples: {np.sum(np.abs(safe_pressures) > 1e-6)}/{len(safe_pressures)}")

    if output_wav_path is None:
        output_wav_path = os.path.join(
            os.path.dirname(__file__),
            "output",
            "phase4_listener.wav",
        )
    _write_listener_wav(
        output_wav_path,
        output_sample_rate_hz,
        output_pressures,
        normalize=normalize_audio,
        volume=volume,
    )
    print(f"  WAV written: {output_wav_path}")

    if audio_stream:
        audio_stream.stop()

    print("\n" + "=" * 60)
    print("Demo complete")
    print("=" * 60)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Phase 4 end-to-end demo (offline WAV output)")
    parser.add_argument(
        "--output-wav",
        default=os.path.join(os.path.dirname(__file__), "output", "phase4_listener.wav"),
        help="Output WAV path",
    )
    parser.add_argument(
        "--enable-audio",
        action="store_true",
        help="Enable PortAudio output (optional)",
    )
    parser.add_argument(
        "--no-normalize",
        action="store_true",
        help="Disable normalization when writing WAV",
    )
    parser.add_argument(
        "--volume",
        type=float,
        default=0.8,
        help="Target peak when normalizing (0.0-1.0)",
    )
    parser.add_argument(
        "--air-absorption-db-per-m-at-1khz",
        type=float,
        default=0.01,
        help="Air absorption at 1 kHz in dB/m (frequency-dependent model)",
    )
    parser.add_argument(
        "--cfl-safety",
        type=float,
        default=0.9,
        help="CFL safety factor (0 < value <= 1; smaller is more conservative)",
    )
    parser.add_argument(
        "--boundary-model",
        type=str,
        default="biot",
        choices=("rigid", "simple", "biot"),
        help="Boundary model: rigid, simple absorber, or biot impedance filter",
    )
    parser.add_argument(
        "--boundary-absorption",
        type=float,
        default=0.5,
        help="Boundary absorption for --boundary-model simple (0=rigid, 1=fully absorbing)",
    )
    parser.add_argument(
        "--biot-filter-order",
        type=int,
        default=2,
        help="Biot impedance filter order (>= 1)",
    )
    parser.add_argument(
        "--biot-fmin-hz",
        type=float,
        default=100.0,
        help="Minimum frequency for Biot impedance fit (Hz)",
    )
    parser.add_argument(
        "--biot-fmax-hz",
        type=float,
        default=10000.0,
        help="Maximum frequency for Biot impedance fit (Hz)",
    )
    parser.add_argument(
        "--biot-num-frequencies",
        type=int,
        default=128,
        help="Number of frequency samples for Biot impedance fit",
    )
    parser.add_argument(
        "--biot-optimization-method",
        type=str,
        default="L-BFGS-B",
        help="Optimization method for Biot impedance fit",
    )
    parser.add_argument(
        "--global-damping",
        type=float,
        default=0.0,
        help="Uniform damping coefficient sigma [1/s] (0 disables)",
    )
    parser.add_argument(
        "--grid-size",
        type=int,
        default=64,
        help="Cubic grid size (nx=ny=nz)",
    )
    parser.add_argument(
        "--grid-spacing",
        type=float,
        default=0.01,
        help="Grid spacing in meters (dx=dy=dz)",
    )
    parser.add_argument(
        "--diff-source",
        dest="diff_source",
        action="store_true",
        help="Differentiate source (PFFDTD-style single-precision safeguard)",
    )
    parser.add_argument(
        "--no-diff-source",
        dest="diff_source",
        action="store_false",
        help="Disable diff_source filtering",
    )
    parser.set_defaults(diff_source=True)
    parser.add_argument(
        "--diff-source-highpass-hz",
        type=float,
        default=10.0,
        help="High-pass cutoff for diff_source integrator (Hz)",
    )
    parser.add_argument(
        "--diff-source-order",
        type=int,
        default=4,
        help="High-pass Butterworth order for diff_source integrator",
    )
    parser.add_argument(
        "--source-scale",
        type=float,
        default=1.0,
        help="Base scale multiplier for source injection",
    )
    parser.add_argument(
        "--auto-source-scale",
        dest="auto_source_scale",
        action="store_true",
        help="Enable 1/sqrt(N) scaling for multiple sources (default)",
    )
    parser.add_argument(
        "--no-auto-source-scale",
        dest="auto_source_scale",
        action="store_false",
        help="Disable 1/sqrt(N) scaling",
    )
    parser.set_defaults(auto_source_scale=True)
    parser.add_argument(
        "--tail-seconds",
        type=float,
        default=1.0,
        help="Extra ring-down duration after source (s)",
    )
    parser.add_argument(
        "--drops",
        type=str,
        default=None,
        help="Comma-separated radius_m:depth_m list, e.g. '0.001:0.05,0.0015:0.05'",
    )
    parser.add_argument(
        "--drop-count",
        type=int,
        default=3,
        help="Number of drops when --drops is not set",
    )
    parser.add_argument(
        "--drop-radius-min-mm",
        type=float,
        default=1.0,
        help="Minimum drop radius in mm when --drops is not set",
    )
    parser.add_argument(
        "--drop-radius-max-mm",
        type=float,
        default=2.0,
        help="Maximum drop radius in mm when --drops is not set",
    )
    parser.add_argument(
        "--drop-depth-m",
        type=float,
        default=0.05,
        help="Bubble depth in meters when --drops is not set",
    )
    parser.add_argument(
        "--drop-interval-seconds",
        type=float,
        default=0.05,
        help="Spacing between drop onsets in seconds (0 = simultaneous)",
    )
    parser.add_argument(
        "--drop-jitter-seconds",
        type=float,
        default=0.0,
        help="Uniform jitter added to each drop onset (seconds)",
    )
    parser.add_argument(
        "--drop-jitter-seed",
        type=int,
        default=0,
        help="RNG seed for drop onset jitter",
    )
    args = parser.parse_args()
    demo_complete_system(
        enable_audio=args.enable_audio,
        output_wav_path=args.output_wav,
        normalize_audio=not args.no_normalize,
        volume=args.volume,
        air_absorption_db_per_m_at_1khz=args.air_absorption_db_per_m_at_1khz,
        cfl_safety=args.cfl_safety,
        boundary_model=args.boundary_model,
        boundary_absorption=args.boundary_absorption,
        biot_filter_order=args.biot_filter_order,
        biot_fmin_hz=args.biot_fmin_hz,
        biot_fmax_hz=args.biot_fmax_hz,
        biot_num_frequencies=args.biot_num_frequencies,
        biot_optimization_method=args.biot_optimization_method,
        global_damping=args.global_damping,
        grid_size=args.grid_size,
        grid_spacing=args.grid_spacing,
        diff_source=args.diff_source,
        diff_source_highpass_hz=args.diff_source_highpass_hz,
        diff_source_order=args.diff_source_order,
        source_scale=args.source_scale,
        auto_source_scale=args.auto_source_scale,
        tail_seconds=args.tail_seconds,
        drops_spec=args.drops,
        drop_count=args.drop_count,
        drop_radius_min_mm=args.drop_radius_min_mm,
        drop_radius_max_mm=args.drop_radius_max_mm,
        drop_depth_m=args.drop_depth_m,
        drop_interval_s=args.drop_interval_seconds,
        drop_jitter_s=args.drop_jitter_seconds,
        drop_jitter_seed=args.drop_jitter_seed,
    )
