"""
サンプル音声生成スクリプト

水琴窟の気泡音のサンプルWAVファイルを生成します。
"""

from src.physics.audio_export import (
    save_minnaert_waveform_to_wav,
    save_multiple_bubbles_to_wav,
)
from src.physics.drop_physics import calculate_collision_parameters
from src.physics.regime_detection import detect_bubble_regime


def generate_sample_bubbles():
    """個別の気泡音を生成"""
    print("個別の気泡音を生成中...")
    
    test_cases = [
        (0.5e-3, 0.1, "小さな気泡 (0.5mm)"),
        (1.0e-3, 0.3, "中程度の気泡 (1.0mm)"),
        (1.5e-3, 0.3, "中程度の気泡 (1.5mm)"),
        (2.0e-3, 0.5, "大きな気泡 (2.0mm)"),
    ]
    
    generated_files = []
    for radius_m, water_level_m, desc in test_cases:
        filename = save_minnaert_waveform_to_wav(
            radius_m, water_level_m, duration_s=0.2, volume=0.8
        )
        generated_files.append(filename)
        print(f"  {desc}: {filename}")
    
    return generated_files


def generate_realistic_sequence():
    """現実的な水滴落下シーケンスを生成"""
    print("\n現実的な水滴落下シーケンスを生成中...")
    
    # レジームマップ内に入るパラメータを選択
    # Fr=10.0の場合: We_l ≈ 62.4, We_u ≈ 85.3
    # 適切な水滴パラメータを計算
    
    # 例: 半径1.8mm, 落下高さ0.4m → We ≈ 70, Fr ≈ 10
    drop_radius_mm = 1.8
    fall_height_m = 0.4
    temp_c = 20.0
    water_level_m = 0.3
    
    v, we, fr = calculate_collision_parameters(drop_radius_mm, fall_height_m, temp_c)
    is_bubble, bubble_radius = detect_bubble_regime(we, fr)
    
    if is_bubble:
        print(f"  水滴: 半径={drop_radius_mm}mm, 落下高さ={fall_height_m}m")
        print(f"  We={we:.2f}, Fr={fr:.2f} → 気泡生成: あり")
        print(f"  気泡半径: {bubble_radius*1000:.3f} mm")
        
        filename = save_minnaert_waveform_to_wav(
            bubble_radius, water_level_m, duration_s=0.3, volume=0.8
        )
        print(f"  生成ファイル: {filename}")
        return filename
    else:
        print(f"  このパラメータでは気泡生成なし（We={we:.2f}, Fr={fr:.2f}）")
        return None


def generate_water_droplet_sequence():
    """複数の水滴による連続音を生成"""
    print("\n複数の水滴による連続音を生成中...")
    
    # レジームマップ内に入るパラメータで複数の水滴をシミュレート
    # 各水滴は異なるタイミングで落下
    
    bubble_params = []
    
    # 水滴1: 半径1.8mm, 落下高さ0.4m
    drop1_radius = 1.8
    drop1_height = 0.4
    v1, we1, fr1 = calculate_collision_parameters(drop1_radius, drop1_height, 20.0)
    is_bubble1, bubble_radius1 = detect_bubble_regime(we1, fr1)
    
    if is_bubble1:
        bubble_params.append((bubble_radius1, 0.3, 0.25, 0.0))  # 0秒から開始
    
    # 水滴2: 半径2.0mm, 落下高さ0.5m
    drop2_radius = 2.0
    drop2_height = 0.5
    v2, we2, fr2 = calculate_collision_parameters(drop2_radius, drop2_height, 20.0)
    is_bubble2, bubble_radius2 = detect_bubble_regime(we2, fr2)
    
    if is_bubble2:
        bubble_params.append((bubble_radius2, 0.3, 0.25, 0.4))  # 0.4秒から開始
    
    # 水滴3: 半径1.5mm, 落下高さ0.35m
    drop3_radius = 1.5
    drop3_height = 0.35
    v3, we3, fr3 = calculate_collision_parameters(drop3_radius, drop3_height, 20.0)
    is_bubble3, bubble_radius3 = detect_bubble_regime(we3, fr3)
    
    if is_bubble3:
        bubble_params.append((bubble_radius3, 0.3, 0.25, 0.8))  # 0.8秒から開始
    
    if bubble_params:
        filename = save_multiple_bubbles_to_wav(
            bubble_params, output_filename='water_droplet_sequence.wav', volume=0.8
        )
        print(f"  生成ファイル: {filename}")
        print(f"  気泡数: {len(bubble_params)}")
        return filename
    else:
        print("  気泡生成がなかったため、WAVファイルは生成されませんでした")
        return None


def main():
    """メイン実行"""
    print("="*60)
    print("水琴窟気泡音サンプル生成")
    print("="*60)
    
    # 個別の気泡音を生成
    individual_files = generate_sample_bubbles()
    
    # 現実的なシーケンスを生成
    realistic_file = generate_realistic_sequence()
    
    # 複数の水滴による連続音を生成
    sequence_file = generate_water_droplet_sequence()
    
    print("\n" + "="*60)
    print("生成完了！")
    print("="*60)
    print("\n生成されたWAVファイル:")
    for f in individual_files:
        print(f"  - {f}")
    if realistic_file:
        print(f"  - {realistic_file}")
    if sequence_file:
        print(f"  - {sequence_file}")


if __name__ == '__main__':
    main()

