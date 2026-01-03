"""
FDTDソルバーの統合テスト

注: CUDA実装のテストは、C++の単体テストとして実装する必要があります。
ここでは、Python部分（Biot理論とフィルタ設計）の統合テストを行います。
"""

import pytest
import numpy as np
from src.fdtd.biot_filter_design import (
    BiotParameters,
    calculate_theoretical_reflection_coefficient,
    design_impedance_filter,
    iir_filter_response,
    get_default_ceramic_params
)


class TestBiotFilterIntegration:
    """Biot理論とフィルタ設計の統合テスト"""
    
    def test_theory_to_filter_pipeline(self):
        """理論計算からフィルタ設計までのパイプライン"""
        # 1. Biotパラメータの設定
        params = get_default_ceramic_params()
        
        # 2. 理論反射係数の計算
        frequencies = np.logspace(2, 4, 500)  # 100Hz - 10kHz
        omega = 2.0 * np.pi * frequencies
        R_theory = calculate_theoretical_reflection_coefficient(omega, params)
        
        # 理論値の妥当性チェック
        assert R_theory.shape == omega.shape
        assert np.all(np.abs(R_theory) <= 1.0 + 1e-10)
        
        # 3. フィルタ設計
        b, a, info = design_impedance_filter(
            params,
            filter_order=2,
            frequency_range=(100.0, 10000.0),
            num_frequencies=100,
            optimization_method='L-BFGS-B'
        )
        
        # フィルタ係数の妥当性チェック
        assert len(b) == 3
        assert len(a) == 3
        assert a[0] == 1.0
        assert info['is_stable'] == True
        
        # 4. フィルタ応答の計算
        R_filter = iir_filter_response(b, a, omega)
        
        # フィルタ応答の妥当性チェック
        assert R_filter.shape == omega.shape
        assert np.all(np.isfinite(R_filter))
        
        # 5. 誤差評価
        error = np.abs(R_theory - R_filter)**2
        mse = np.mean(error)
        mse_db = 10.0 * np.log10(mse + 1e-10)
        
        # 誤差が許容範囲内であることを確認（緩い条件）
        assert mse_db < -10.0, f"MSE too large: {mse_db:.2f} dB"
    
    def test_multiple_parameter_sets(self):
        """複数のBiotパラメータセットでのテスト"""
        # 異なる空隙率でのテスト
        param_sets = [
            BiotParameters(0.2, 30000.0, 1.3, 40e-6, 80e-6),
            BiotParameters(0.3, 50000.0, 1.5, 50e-6, 100e-6),
            BiotParameters(0.4, 70000.0, 1.7, 60e-6, 120e-6),
        ]
        
        for params in param_sets:
            # 理論反射係数の計算
            frequencies = np.logspace(2, 4, 200)
            omega = 2.0 * np.pi * frequencies
            R_theory = calculate_theoretical_reflection_coefficient(omega, params)
            
            # すべての周波数で反射係数が1以下であることを確認
            assert np.all(np.abs(R_theory) <= 1.0 + 1e-10)
            
            # フィルタ設計（低次数で高速化）
            b, a, info = design_impedance_filter(
                params,
                filter_order=2,
                frequency_range=(100.0, 10000.0),
                num_frequencies=50,
                optimization_method='L-BFGS-B'
            )
            
            # フィルタは安定である必要がある
            assert info['is_stable'] == True


class TestFilterStability:
    """フィルタの安定性テスト"""
    
    def test_filter_stability_across_frequencies(self):
        """様々な周波数範囲でのフィルタ安定性"""
        params = get_default_ceramic_params()
        
        frequency_ranges = [
            (100.0, 1000.0),
            (500.0, 5000.0),
            (1000.0, 10000.0),
        ]
        
        for f_min, f_max in frequency_ranges:
            b, a, info = design_impedance_filter(
                params,
                filter_order=2,
                frequency_range=(f_min, f_max),
                num_frequencies=50,
                optimization_method='L-BFGS-B'
            )
            
            # すべてのフィルタが安定であることを確認
            assert info['is_stable'] == True, \
                f"Filter unstable for range ({f_min}, {f_max})"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])

