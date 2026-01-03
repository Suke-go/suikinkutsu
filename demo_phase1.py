"""
Phase 1 デモスクリプト

物理モデルの動作を確認できるデモです。
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.io import wavfile
from src.physics.drop_physics import calculate_collision_parameters
from src.physics.regime_detection import detect_bubble_regime
from src.physics.minnaert_source import generate_minnaert_waveform


def demo_collision_parameters():
    """衝突物理パラメータの計算デモ"""
    print("\n" + "="*60)
    print("デモ1: 衝突物理パラメータの計算")
    print("="*60)
    
    test_cases = [
        (1.0, 0.1, 20.0, "小さな水滴、低い落下"),
        (2.0, 0.5, 20.0, "中程度の水滴、中程度の落下"),
        (3.0, 1.0, 20.0, "大きな水滴、高い落下"),
    ]
    
    for radius_mm, height_m, temp_c, desc in test_cases:
        v, we, fr = calculate_collision_parameters(radius_mm, height_m, temp_c)
        print(f"\n{desc}")
        print(f"  水滴半径: {radius_mm} mm, 落下高さ: {height_m} m, 水温: {temp_c} °C")
        print(f"  衝突速度: {v:.3f} m/s")
        print(f"  ウェーバー数: {we:.2f}")
        print(f"  フルード数: {fr:.2f}")


def demo_regime_map():
    """レジームマップの可視化"""
    print("\n" + "="*60)
    print("デモ2: レジームマップの可視化")
    print("="*60)
    
    # フルード数の範囲
    fr_range = np.logspace(0.5, 1.5, 100)  # 約3.2から31.6まで
    
    # レジームマップの境界
    we_lower = 41.3 * (fr_range ** 0.179)
    we_upper = 48.3 * (fr_range ** 0.247)
    
    # テストケース
    test_drops = [
        (1.0, 0.1, "小さな水滴、低い落下"),
        (2.0, 0.5, "中程度の水滴、中程度の落下"),
        (3.0, 1.0, "大きな水滴、高い落下"),
    ]
    
    # 可視化
    plt.figure(figsize=(10, 6))
    plt.fill_between(fr_range, we_lower, we_upper, alpha=0.3, label='気泡生成領域', color='green')
    plt.plot(fr_range, we_lower, 'b-', linewidth=2, label='下限: We = 41.3 * Fr^0.179')
    plt.plot(fr_range, we_upper, 'r-', linewidth=2, label='上限: We = 48.3 * Fr^0.247')
    
    # テストケースのプロット
    colors = ['red', 'orange', 'purple']
    for i, (radius_mm, height_m, desc) in enumerate(test_drops):
        v, we, fr = calculate_collision_parameters(radius_mm, height_m, 20.0)
        is_bubble, _ = detect_bubble_regime(we, fr)
        marker = 'o' if is_bubble else 'x'
        color = 'green' if is_bubble else 'red'
        plt.scatter(fr, we, s=200, marker=marker, color=color, 
                   label=f'{desc} (We={we:.1f}, Fr={fr:.1f})', zorder=5)
    
    plt.xlabel('フルード数 Fr', fontsize=12)
    plt.ylabel('ウェーバー数 We', fontsize=12)
    plt.title('Oguz & Prosperetti レジームマップ', fontsize=14, fontweight='bold')
    plt.legend(loc='upper left', fontsize=9)
    plt.grid(True, alpha=0.3)
    plt.xscale('log')
    plt.yscale('log')
    plt.tight_layout()
    plt.savefig('regime_map_demo.png', dpi=150)
    print("\nレジームマップを 'regime_map_demo.png' に保存しました")
    plt.close()


def demo_minnaert_waveforms():
    """Minnaert波形の可視化"""
    print("\n" + "="*60)
    print("デモ3: Minnaert波形の生成と可視化")
    print("="*60)
    
    test_cases = [
        (0.5e-3, 0.1, "小さな気泡 (0.5mm), 低い水位"),
        (1.0e-3, 0.3, "中程度の気泡 (1.0mm), 中程度の水位"),
        (2.0e-3, 0.5, "大きな気泡 (2.0mm), 高い水位"),
    ]
    
    fig, axes = plt.subplots(len(test_cases), 1, figsize=(12, 10))
    
    for idx, (radius_m, water_level_m, desc) in enumerate(test_cases):
        time, waveform, params = generate_minnaert_waveform(
            radius_m, water_level_m, duration_s=0.05, sample_rate_hz=48000.0
        )
        
        ax = axes[idx]
        ax.plot(time * 1000, waveform, 'b-', linewidth=1.5)
        ax.set_xlabel('時間 [ms]', fontsize=10)
        ax.set_ylabel('振幅', fontsize=10)
        ax.set_title(f'{desc}\n'
                    f'Minnaert周波数: {params["minnaert_frequency_hz"]:.1f} Hz, '
                    f'減衰係数: {params["damping_total"]:.2f} 1/s',
                    fontsize=10)
        ax.grid(True, alpha=0.3)
        
        print(f"\n{desc}")
        print(f"  Minnaert周波数: {params['minnaert_frequency_hz']:.1f} Hz")
        print(f"  ポリトロピック指数: {params['polytropic_index']:.3f}")
        print(f"  総減衰係数: {params['damping_total']:.2f} 1/s")
        print(f"    放射減衰: {params['damping_rad']:.2f} 1/s")
        print(f"    粘性減衰: {params['damping_vis']:.2f} 1/s")
        print(f"    熱的減衰: {params['damping_th']:.2f} 1/s")
    
    plt.tight_layout()
    plt.savefig('minnaert_waveforms_demo.png', dpi=150)
    print("\nMinnaert波形を 'minnaert_waveforms_demo.png' に保存しました")
    plt.close()
    
    # WAVファイルの生成
    print("\nWAVファイルを生成中...")
    for idx, (radius_m, water_level_m, desc) in enumerate(test_cases):
        time, waveform, params = generate_minnaert_waveform(
            radius_m, water_level_m, duration_s=0.1, sample_rate_hz=48000.0
        )
        
        # 波形を正規化（-1.0 ～ 1.0の範囲に）
        max_amplitude = np.max(np.abs(waveform))
        if max_amplitude > 0:
            waveform_normalized = waveform / max_amplitude * 0.8  # 80%の音量に調整
        else:
            waveform_normalized = waveform
        
        # 16-bit PCM形式で保存
        waveform_int16 = np.int16(waveform_normalized * 32767)
        filename = f'minnaert_bubble_{idx+1}_{int(radius_m*1000)}mm.wav'
        wavfile.write(filename, int(params['sample_rate_hz']), waveform_int16)
        print(f"  {filename}: {params['minnaert_frequency_hz']:.1f} Hz")


def demo_end_to_end():
    """エンドツーエンドデモ: 水滴から音源波形まで"""
    print("\n" + "="*60)
    print("デモ4: エンドツーエンド - 水滴パラメータから音源波形まで")
    print("="*60)
    
    # シミュレーション: 複数の水滴が落下する
    drops = [
        (2.0, 0.5, 20.0, 0.3),  # 半径2mm, 高さ0.5m, 水温20°C, 水位0.3m
        (1.5, 0.3, 20.0, 0.3),
        (2.5, 0.7, 20.0, 0.3),
    ]
    
    all_waveforms = []
    all_times = []
    
    for i, (radius_mm, height_m, temp_c, water_level_m) in enumerate(drops):
        print(f"\n水滴 {i+1}: 半径={radius_mm}mm, 落下高さ={height_m}m")
        
        # Step 1: 衝突物理パラメータ
        v, we, fr = calculate_collision_parameters(radius_mm, height_m, temp_c)
        print(f"  衝突速度: {v:.3f} m/s, We={we:.2f}, Fr={fr:.2f}")
        
        # Step 2: レジーム判定
        is_bubble, bubble_radius = detect_bubble_regime(we, fr)
        
        if is_bubble:
            print(f"  [OK] 気泡生成: あり, 気泡半径: {bubble_radius*1000:.3f} mm")
            
            # Step 3: Minnaert波形生成
            time, waveform, params = generate_minnaert_waveform(
                bubble_radius, water_level_m, duration_s=0.1
            )
            print(f"  Minnaert周波数: {params['minnaert_frequency_hz']:.1f} Hz")
            
            all_waveforms.append(waveform)
            all_times.append(time)
        else:
            print(f"  [NG] 気泡生成: なし（スプラッシュノイズのみ）")
    
    # 可視化: すべての波形を重ねて表示
    if all_waveforms:
        plt.figure(figsize=(12, 6))
        for i, (time, waveform) in enumerate(zip(all_times, all_waveforms)):
            plt.plot(time * 1000, waveform, label=f'水滴 {i+1}', linewidth=1.5, alpha=0.7)
        
        plt.xlabel('時間 [ms]', fontsize=12)
        plt.ylabel('振幅', fontsize=12)
        plt.title('複数の水滴による気泡音の合成', fontsize=14, fontweight='bold')
        plt.legend()
        plt.grid(True, alpha=0.3)
        plt.tight_layout()
        plt.savefig('end_to_end_demo.png', dpi=150)
        print("\nエンドツーエンド結果を 'end_to_end_demo.png' に保存しました")
        plt.close()
        
        # 合成波形のWAVファイル生成
        if len(all_waveforms) > 0:
            # すべての波形を時間軸で合成
            max_time = max([t[-1] for t in all_times])
            sample_rate = 48000
            total_samples = int(max_time * sample_rate)
            combined_waveform = np.zeros(total_samples)
            
            for time, waveform in zip(all_times, all_waveforms):
                start_idx = int(time[0] * sample_rate)
                end_idx = start_idx + len(waveform)
                if end_idx <= total_samples:
                    combined_waveform[start_idx:end_idx] += waveform
            
            # 正規化
            max_amplitude = np.max(np.abs(combined_waveform))
            if max_amplitude > 0:
                combined_waveform = combined_waveform / max_amplitude * 0.8
            
            # WAVファイルとして保存
            waveform_int16 = np.int16(combined_waveform * 32767)
            wavfile.write('end_to_end_combined.wav', sample_rate, waveform_int16)
            print("  合成波形を 'end_to_end_combined.wav' に保存しました")


def main():
    """メインデモ実行"""
    print("\n" + "="*60)
    print("水琴窟物理計算合成システム - Phase 1 デモ")
    print("="*60)
    
    try:
        demo_collision_parameters()
        demo_regime_map()
        demo_minnaert_waveforms()
        demo_end_to_end()
        
        print("\n" + "="*60)
        print("すべてのデモが完了しました！")
        print("="*60)
        print("\n生成されたファイル:")
        print("  - regime_map_demo.png: レジームマップの可視化")
        print("  - minnaert_waveforms_demo.png: Minnaert波形の可視化")
        print("  - end_to_end_demo.png: エンドツーエンド結果")
        print("  - minnaert_bubble_*.wav: 個別の気泡音（WAVファイル）")
        print("  - end_to_end_combined.wav: 合成波形（WAVファイル）")
        
    except ImportError as e:
        print(f"\nエラー: matplotlibがインストールされていません")
        print("インストール: uv add matplotlib")
        print(f"詳細: {e}")
    except Exception as e:
        print(f"\nエラーが発生しました: {e}")
        import traceback
        traceback.print_exc()


if __name__ == '__main__':
    main()

