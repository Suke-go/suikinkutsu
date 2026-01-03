"""
Phase 3 デモスクリプト

FDTDソルバーの主要機能をデモンストレーションします。
- Task 3.1: Biot理論とIIRフィルタ設計
- Task 3.2: 27点IWBスキーム（CUDA実装の説明）
- Task 3.3: 境界条件処理（DIF + IBM）
"""

import numpy as np
import matplotlib.pyplot as plt
from src.fdtd.biot_filter_design import (
    BiotParameters,
    calculate_theoretical_reflection_coefficient,
    design_impedance_filter,
    get_default_ceramic_params,
    iir_filter_response
)


def demo_biot_theory():
    """デモ1: Biot理論の計算"""
    print("=" * 60)
    print("デモ1: Biot理論による多孔質セラミックスの特性計算")
    print("=" * 60)
    
    # デフォルトパラメータを使用
    params = get_default_ceramic_params()
    
    print(f"\nBiotパラメータ:")
    print(f"  空隙率: {params.porosity:.3f}")
    print(f"  流れ抵抗: {params.flow_resistivity:.1f} Pa·s/m²")
    print(f"  屈曲度: {params.tortuosity:.2f}")
    print(f"  粘性特性長: {params.characteristic_length_viscous*1e6:.1f} μm")
    print(f"  熱特性長: {params.characteristic_length_thermal*1e6:.1f} μm")
    
    # 周波数範囲
    frequencies = np.logspace(2, 4, 1000)  # 100Hz - 10kHz
    omega = 2.0 * np.pi * frequencies
    
    # 理論反射係数の計算
    R_theory = calculate_theoretical_reflection_coefficient(omega, params)
    
    # 可視化
    fig, axes = plt.subplots(2, 1, figsize=(10, 8))
    
    # 振幅特性
    axes[0].semilogx(frequencies, 20 * np.log10(np.abs(R_theory) + 1e-10), 'b-', linewidth=2)
    axes[0].set_xlabel('周波数 [Hz]')
    axes[0].set_ylabel('反射係数 [dB]')
    axes[0].set_title('理論反射係数（振幅特性）')
    axes[0].grid(True, alpha=0.3)
    axes[0].set_xlim(100, 10000)
    
    # 位相特性
    axes[1].semilogx(frequencies, np.angle(R_theory) * 180 / np.pi, 'r-', linewidth=2)
    axes[1].set_xlabel('周波数 [Hz]')
    axes[1].set_ylabel('位相 [度]')
    axes[1].set_title('理論反射係数（位相特性）')
    axes[1].grid(True, alpha=0.3)
    axes[1].set_xlim(100, 10000)
    
    plt.tight_layout()
    plt.savefig('biot_reflection_coefficient.png', dpi=150)
    print(f"\n可視化結果を保存: biot_reflection_coefficient.png")
    plt.close()


def demo_filter_design():
    """デモ2: IIRフィルタ設計"""
    print("\n" + "=" * 60)
    print("デモ2: IIRフィルタ係数の最適化")
    print("=" * 60)
    
    params = get_default_ceramic_params()
    
    print("\nフィルタ設計を開始...")
    print("（計算に時間がかかる場合があります）")
    
    # フィルタ設計（低次数で高速化）
    b, a, info = design_impedance_filter(
        params,
        filter_order=3,
        frequency_range=(100.0, 10000.0),
        num_frequencies=200,
        optimization_method='L-BFGS-B'
    )
    
    print(f"\nフィルタ設計結果:")
    print(f"  分子係数 (b): {b}")
    print(f"  分母係数 (a): {a}")
    print(f"  MSE: {info['mse']:.6e}")
    print(f"  MSE (dB): {info['mse_db']:.2f} dB")
    print(f"  安定性: {'安定' if info['is_stable'] else '不安定'}")
    print(f"  最適化成功: {info['optimization_success']}")
    
    if info['mse_db'] < -30.0:
        print("  ✓ 目標達成: MSE < -30dB")
    else:
        print(f"  ⚠ 目標未達成: MSE = {info['mse_db']:.2f} dB (目標: < -30dB)")
    
    # 理論値との比較
    frequencies = np.logspace(2, 4, 1000)
    omega = 2.0 * np.pi * frequencies
    R_theory = calculate_theoretical_reflection_coefficient(omega, params)
    R_filter = iir_filter_response(b, a, omega)
    
    # 可視化
    fig, axes = plt.subplots(2, 1, figsize=(10, 8))
    
    # 振幅特性の比較
    axes[0].semilogx(frequencies, 20 * np.log10(np.abs(R_theory) + 1e-10), 
                     'b-', linewidth=2, label='理論値')
    axes[0].semilogx(frequencies, 20 * np.log10(np.abs(R_filter) + 1e-10), 
                     'r--', linewidth=2, label='フィルタ近似')
    axes[0].set_xlabel('周波数 [Hz]')
    axes[0].set_ylabel('反射係数 [dB]')
    axes[0].set_title('反射係数の比較（振幅特性）')
    axes[0].legend()
    axes[0].grid(True, alpha=0.3)
    axes[0].set_xlim(100, 10000)
    
    # 誤差
    error = np.abs(R_theory - R_filter)
    axes[1].semilogx(frequencies, 20 * np.log10(error + 1e-10), 'g-', linewidth=2)
    axes[1].set_xlabel('周波数 [Hz]')
    axes[1].set_ylabel('誤差 [dB]')
    axes[1].set_title('理論値との誤差')
    axes[1].grid(True, alpha=0.3)
    axes[1].set_xlim(100, 10000)
    axes[1].axhline(y=-30, color='r', linestyle='--', label='目標 (-30dB)')
    axes[1].legend()
    
    plt.tight_layout()
    plt.savefig('filter_design_comparison.png', dpi=150)
    print(f"\n可視化結果を保存: filter_design_comparison.png")
    plt.close()


def demo_cuda_info():
    """デモ3: CUDA実装の説明"""
    print("\n" + "=" * 60)
    print("デモ3: CUDA実装の説明")
    print("=" * 60)
    
    print("\n27点IWBスキームのCUDA実装:")
    print("  - ファイル: src/fdtd/cuda_iwb_solver.cu")
    print("  - カーネル: update_pressure_iwb_kernel")
    print("  - 特徴:")
    print("    * 27点ステンシルによる高精度計算")
    print("    * 数値分散の最小化")
    print("    * GPU並列化による高速処理")
    
    print("\n境界条件処理:")
    print("  - ファイル: src/fdtd/cuda_boundary_conditions.cu")
    print("  - DIF（デジタル・インピーダンス・フィルタ）:")
    print("    * IIRフィルタによる周波数依存境界条件")
    print("  - IBM（埋め込み境界法）:")
    print("    * 簡易版を実装（Phase 2完了後に完全版と統合予定）")
    
    print("\nビルド方法:")
    print("  mkdir build")
    print("  cd build")
    print("  cmake ..")
    print("  cmake --build .")
    
    print("\n注意:")
    print("  - CUDA Toolkit 12.x以上が必要です")
    print("  - RTX 4060 (Compute Capability 8.9) を想定しています")
    print("  - Pythonバインディングは未実装のため、C++から直接使用する必要があります")


def main():
    """メインデモ"""
    print("\n" + "=" * 60)
    print("Phase 3: FDTDソルバーのデモ")
    print("=" * 60)
    
    try:
        # デモ1: Biot理論
        demo_biot_theory()
        
        # デモ2: フィルタ設計
        demo_filter_design()
        
        # デモ3: CUDA実装の説明
        demo_cuda_info()
        
        print("\n" + "=" * 60)
        print("デモ完了")
        print("=" * 60)
        print("\n生成されたファイル:")
        print("  - biot_reflection_coefficient.png")
        print("  - filter_design_comparison.png")
        
    except Exception as e:
        print(f"\nエラーが発生しました: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()

