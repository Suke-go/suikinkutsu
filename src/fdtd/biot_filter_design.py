"""
Task 3.1: 境界フィルタ係数算出

Biot理論に基づいて多孔質セラミックスの周波数依存インピーダンスを計算し、
IIRフィルタ係数を最適化してDIF（デジタル・インピーダンス・フィルタ）を設計します。
"""

import numpy as np
from scipy import optimize, signal
from typing import Dict, Tuple, Optional
from dataclasses import dataclass


# 物理定数
AIR_DENSITY = 1.204  # kg/m³ (20°C, 1 atm)
SOUND_SPEED_AIR = 343.0  # m/s (20°C)
AIR_SPECIFIC_HEAT_RATIO = 1.4  # 空気の比熱比


@dataclass
class BiotParameters:
    """多孔質セラミックスのBiotパラメータ"""
    porosity: float  # 空隙率 φ (0 < φ < 1)
    flow_resistivity: float  # 流れ抵抗 σ [Pa·s/m²]
    tortuosity: float  # 屈曲度 α∞ (≥ 1)
    characteristic_length_viscous: float  # 粘性特性長 Λ [m]
    characteristic_length_thermal: float  # 熱特性長 Λ' [m]
    
    def __post_init__(self):
        """パラメータの妥当性チェック"""
        if not (0 < self.porosity < 1):
            raise ValueError(f"Porosity must be in (0, 1), got {self.porosity}")
        if self.flow_resistivity <= 0:
            raise ValueError(f"Flow resistivity must be positive, got {self.flow_resistivity}")
        if self.tortuosity < 1:
            raise ValueError(f"Tortuosity must be >= 1, got {self.tortuosity}")
        if self.characteristic_length_viscous <= 0:
            raise ValueError(f"Viscous characteristic length must be positive")
        if self.characteristic_length_thermal <= 0:
            raise ValueError(f"Thermal characteristic length must be positive")


def calculate_effective_density(
    omega: np.ndarray,
    biot_params: BiotParameters
) -> np.ndarray:
    """
    Biot理論から実効密度 ρ_eff(ω) を計算
    
    Args:
        omega: 角周波数ベクトル [rad/s]
        biot_params: Biotパラメータ
    
    Returns:
        実効密度の複素配列 [kg/m³]
    """
    phi = biot_params.porosity
    sigma = biot_params.flow_resistivity
    alpha_inf = biot_params.tortuosity
    Lambda = biot_params.characteristic_length_viscous
    
    # 空気の動粘度 [m²/s]
    nu = 1.5e-5  # 20°Cでの空気の動粘度
    
    # 粘性境界層の厚さに関連するパラメータ
    # s = sqrt(2*nu/omega) は粘性境界層の厚さの目安
    # ここでは特性長Λとの比を考慮
    
    # 粘性関数 F(ω) の計算（Johnson-Champoux-Allardモデル）
    # F(ω) = sqrt(1 + j * 4 * alpha_inf^2 * nu * rho0 / (sigma * phi * Lambda^2))
    # 簡略化: F(ω) ≈ sqrt(1 + j * omega / omega_v)
    # ここで omega_v は粘性カットオフ周波数
    
    omega_v = sigma * phi / (alpha_inf * AIR_DENSITY)
    
    # 実効密度の計算
    # ρ_eff = alpha_inf * rho0 * [1 + F(omega)]
    # より正確には: ρ_eff = alpha_inf * rho0 * [1 + sigma*phi/(j*omega*alpha_inf*rho0) * F(omega)]
    
    # Johnson-Champoux-Allard (JCA) モデル
    # F(ω) = sqrt(1 + j * 4 * alpha_inf^2 * nu * rho0 / (sigma * phi * Lambda^2))
    F_v = np.sqrt(1.0 + 1j * 4.0 * alpha_inf**2 * nu * AIR_DENSITY / 
                  (sigma * phi * Lambda**2))
    
    # 実効密度
    rho_eff = alpha_inf * AIR_DENSITY * (1.0 + sigma * phi / (1j * omega * alpha_inf * AIR_DENSITY) * F_v)
    
    return rho_eff


def calculate_effective_bulk_modulus(
    omega: np.ndarray,
    biot_params: BiotParameters
) -> np.ndarray:
    """
    Biot理論から実効体積弾性率 K_eff(ω) を計算
    
    Args:
        omega: 角周波数ベクトル [rad/s]
        biot_params: Biotパラメータ
    
    Returns:
        実効体積弾性率の複素配列 [Pa]
    """
    phi = biot_params.porosity
    sigma = biot_params.flow_resistivity
    Lambda_prime = biot_params.characteristic_length_thermal
    
    # 空気の熱拡散率 [m²/s]
    kappa = 2.0e-5  # 20°Cでの空気の熱拡散率
    
    # 熱関数 F'(ω) の計算（JCAモデル）
    # F'(ω) = sqrt(1 + j * 4 * kappa * rho0 * cp / (sigma' * phi * Lambda'^2))
    # 簡略化版
    
    # 熱カットオフ周波数（近似）
    omega_t = kappa / (Lambda_prime**2)
    
    # 熱関数
    F_t = np.sqrt(1.0 + 1j * omega / omega_t)
    
    # 実効体積弾性率
    # K_eff = gamma * P0 / [gamma - (gamma-1) * F'(omega)]
    # ここで P0 は大気圧、gamma は比熱比
    P0 = 101325.0  # 大気圧 [Pa]
    gamma = AIR_SPECIFIC_HEAT_RATIO
    
    K_eff = gamma * P0 / (gamma - (gamma - 1.0) / F_t)
    
    return K_eff


def calculate_characteristic_impedance(
    omega: np.ndarray,
    biot_params: BiotParameters
) -> np.ndarray:
    """
    特性インピーダンス Z_w(ω) を計算
    
    Z_w(ω) = sqrt(ρ_eff(ω) * K_eff(ω))
    
    Args:
        omega: 角周波数ベクトル [rad/s]
        biot_params: Biotパラメータ
    
    Returns:
        特性インピーダンスの複素配列 [Pa·s/m]
    """
    rho_eff = calculate_effective_density(omega, biot_params)
    K_eff = calculate_effective_bulk_modulus(omega, biot_params)
    
    Z_w = np.sqrt(rho_eff * K_eff)
    
    return Z_w


def calculate_theoretical_reflection_coefficient(
    omega: np.ndarray,
    biot_params: BiotParameters
) -> np.ndarray:
    """
    理論反射係数 R_theory(ω) を計算
    
    R(ω) = (Z_w(ω) - Z0) / (Z_w(ω) + Z0)
    ここで Z0 = ρ0 * c0 は空気の特性インピーダンス
    
    Args:
        omega: 角周波数ベクトル [rad/s]
        biot_params: Biotパラメータ
    
    Returns:
        反射係数の複素配列（複素数のまま）
    """
    Z_w = calculate_characteristic_impedance(omega, biot_params)
    Z0 = AIR_DENSITY * SOUND_SPEED_AIR  # 空気の特性インピーダンス
    
    R = (Z_w - Z0) / (Z_w + Z0)
    
    return R


def iir_filter_response(
    b: np.ndarray,
    a: np.ndarray,
    omega: np.ndarray,
    sample_rate: float = 48000.0
) -> np.ndarray:
    """
    IIRフィルタの周波数応答を計算
    
    Args:
        b: 分子係数
        a: 分母係数
        omega: 角周波数ベクトル [rad/s]
        sample_rate: サンプリングレート [Hz]
    
    Returns:
        周波数応答の複素配列
    """
    # 角周波数を正規化周波数に変換（0からπまで）
    # 正規化角周波数 = omega / sample_rate
    w_normalized = omega / sample_rate
    
    # ナイキスト周波数を超える場合は折り返し
    nyquist = np.pi * sample_rate
    w_normalized = np.clip(w_normalized, 0.0, nyquist)
    
    # scipy.signal.freqzを使用して周波数応答を計算
    # worNに正規化角周波数を直接渡す
    w, h = signal.freqz(b, a, worN=w_normalized)
    
    return h


def check_filter_stability(a: np.ndarray) -> bool:
    """
    フィルタの安定性をチェック（極が単位円内にあるか）
    
    Args:
        a: 分母係数
    
    Returns:
        安定ならTrue
    """
    # 分母多項式の根（極）を計算
    poles = np.roots(a)
    
    # すべての極の絶対値が1未満かチェック
    return np.all(np.abs(poles) < 1.0)


def design_impedance_filter(
    biot_params: BiotParameters,
    filter_order: int = 4,
    frequency_range: Tuple[float, float] = (20.0, 20000.0),
    num_frequencies: int = 1000,
    sample_rate: float = 48000.0,
    optimization_method: str = 'BFGS'
) -> Tuple[np.ndarray, np.ndarray, Dict]:
    """
    BiotパラメータからIIRフィルタ係数を最適化
    
    Args:
        biot_params: Biotパラメータ
        filter_order: フィルタ次数（デフォルト: 4）
        frequency_range: 最適化する周波数範囲 (f_min, f_max) [Hz]
        num_frequencies: 周波数サンプル数
        sample_rate: サンプリングレート [Hz]
        optimization_method: 最適化手法（'BFGS', 'L-BFGS-B', 'SLSQP'など）
    
    Returns:
        (b, a, info): 
            - b: 分子係数
            - a: 分母係数（a[0] = 1.0）
            - info: 最適化情報（MSE、収束状況など）
    """
    # 周波数ベクトルの生成
    f_min, f_max = frequency_range
    frequencies = np.logspace(np.log10(f_min), np.log10(f_max), num_frequencies)
    omega = 2.0 * np.pi * frequencies
    
    # 理論反射係数の計算
    R_theory = calculate_theoretical_reflection_coefficient(omega, biot_params)
    
    # 初期フィルタ係数（Butterworthフィルタを初期値として使用）
    # ただし、これは適切な初期値ではない可能性がある
    # ランダムな初期値から開始
    np.random.seed(42)  # 再現性のため
    
    # フィルタ係数の初期値
    # b: 分子係数 (filter_order + 1個)
    # a: 分母係数 (filter_order + 1個、a[0] = 1.0)
    initial_b = np.random.randn(filter_order + 1) * 0.1
    initial_b[0] = 1.0  # 正規化
    initial_a = np.random.randn(filter_order) * 0.1
    
    # 最適化変数を1次元配列に結合
    initial_params = np.concatenate([initial_b, initial_a])
    
    def objective(params):
        """目的関数: |R_theory(ω) - R_filter(ω)|² の合計"""
        b = params[:filter_order + 1]
        a = np.concatenate([[1.0], params[filter_order + 1:]])
        
        # フィルタの周波数応答を計算
        try:
            R_filter = iir_filter_response(b, a, omega, sample_rate)
        except:
            return 1e10  # エラー時は大きな値を返す
        
        # 安定性チェック
        if not check_filter_stability(a):
            return 1e10  # 不安定な場合は大きなペナルティ
        
        # 誤差の計算
        error = np.abs(R_theory - R_filter)**2
        mse = np.mean(error)
        
        return mse
    
    # 最適化の実行
    result = optimize.minimize(
        objective,
        initial_params,
        method=optimization_method,
        options={'maxiter': 1000, 'disp': True}
    )
    
    # 最適化された係数を取得
    b_opt = result.x[:filter_order + 1]
    a_opt = np.concatenate([[1.0], result.x[filter_order + 1:]])
    
    # 最終的な誤差を計算
    R_filter_final = iir_filter_response(b_opt, a_opt, omega, sample_rate)
    final_mse = np.mean(np.abs(R_theory - R_filter_final)**2)
    final_mse_db = 10.0 * np.log10(final_mse + 1e-10)
    
    # 安定性チェック
    is_stable = check_filter_stability(a_opt)
    
    info = {
        'mse': final_mse,
        'mse_db': final_mse_db,
        'is_stable': is_stable,
        'optimization_success': result.success,
        'optimization_message': result.message,
        'num_iterations': result.nit if hasattr(result, 'nit') else None
    }
    
    return b_opt, a_opt, info


def get_default_ceramic_params() -> BiotParameters:
    """
    多孔質セラミックスのデフォルトBiotパラメータを返す
    
    水琴窟の瓶は多孔質セラミックスで作られていることが多い。
    典型的な値を使用（文献値に基づく）。
    
    Returns:
        デフォルトBiotパラメータ
    """
    return BiotParameters(
        porosity=0.3,  # 30%の空隙率
        flow_resistivity=50000.0,  # 50 kPa·s/m²（中程度の多孔質材料）
        tortuosity=1.5,  # 典型的な屈曲度
        characteristic_length_viscous=50e-6,  # 50 μm
        characteristic_length_thermal=100e-6  # 100 μm
    )

