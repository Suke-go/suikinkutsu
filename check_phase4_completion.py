#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Phase 4実装完成度チェックスクリプト

Phase 4の実装が正しく完了しているかを自動的にチェックします。
"""

import os
import sys
from pathlib import Path

# Windows環境での文字エンコーディング問題を回避
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8', errors='replace')

def check_file_exists(filepath):
    """ファイルが存在するかチェック"""
    if os.path.exists(filepath):
        return True, ""
    return False, f"File not found: {filepath}"

def check_file_contains(filepath, pattern):
    """ファイルに特定のパターンが含まれているかチェック"""
    if not os.path.exists(filepath):
        return False, f"File not found: {filepath}"
    try:
        with open(filepath, 'r', encoding='utf-8') as f:
            content = f.read()
            if pattern in content:
                return True, ""
            return False, f"Pattern '{pattern}' not found in {filepath}"
    except Exception as e:
        return False, f"Error reading file {filepath}: {e}"

def main():
    """メイン関数"""
    print("=" * 60)
    print("Phase 4 実装完成度チェック")
    print("=" * 60)
    
    base_dir = Path(__file__).parent
    score = 0
    max_score = 0
    
    results = []
    
    # Task 4.1: ソフトソース注入の改善
    print("\n[Task 4.1] ソフトソース注入の改善")
    print("-" * 60)
    
    task4_1_files = [
        "src/fdtd/cuda_source_injection.cu",
        "src/fdtd/fdtd_solver.h",
        "src/fdtd/cuda_iwb_solver.cu",
        "src/fdtd/pybind_fdtd.cpp",
        "src/fdtd/__init__.py",
    ]
    
    task4_1_patterns = [
        ("src/fdtd/fdtd_solver.h", "inject_soft_source_time_series"),
        ("src/fdtd/fdtd_solver.h", "inject_multiple_soft_sources"),
        ("src/fdtd/fdtd_solver.h", "get_pressure_at_position"),
        ("src/fdtd/cuda_source_injection.cu", "inject_soft_source_kernel"),
        ("src/fdtd/cuda_source_injection.cu", "inject_multiple_soft_sources_kernel"),
        ("src/fdtd/pybind_fdtd.cpp", "inject_soft_source_time_series"),
        ("src/fdtd/__init__.py", "inject_minnaert_source"),
    ]
    
    task4_1_test_file = "tests/fdtd/test_phase4_integration.py"
    
    for filepath in task4_1_files:
        max_score += 1
        exists, error = check_file_exists(filepath)
        if exists:
            score += 1
            results.append(("OK", filepath, "存在"))
            print(f"  [OK] {filepath}")
        else:
            results.append(("NG", filepath, error))
            print(f"  [NG] {filepath}: {error}")
    
    for filepath, pattern in task4_1_patterns:
        max_score += 1
        found, error = check_file_contains(filepath, pattern)
        if found:
            score += 1
            results.append(("OK", f"{filepath}:{pattern}", "含まれている"))
            print(f"  [OK] {filepath} contains '{pattern}'")
        else:
            results.append(("NG", f"{filepath}:{pattern}", error))
            print(f"  [NG] {filepath}: {error}")
    
    max_score += 1
    exists, error = check_file_exists(task4_1_test_file)
    if exists:
        score += 1
        results.append(("OK", task4_1_test_file, "存在"))
        print(f"  [OK] {task4_1_test_file}")
    else:
        results.append(("NG", task4_1_test_file, error))
        print(f"  [NG] {task4_1_test_file}: {error}")
    
    # Task 4.2: PortAudio統合とリスナー収音
    print("\n[Task 4.2] PortAudio統合とリスナー収音")
    print("-" * 60)
    
    task4_2_files = [
        "src/audio/portaudio_stream.h",
        "src/audio/portaudio_stream.cpp",
        "src/audio/pybind_audio.cpp",
        "src/fdtd/cuda_listener.cu",
    ]
    
    task4_2_patterns = [
        ("src/audio/portaudio_stream.h", "class AudioStream"),
        ("src/audio/portaudio_stream.h", "audio_callback"),
        ("src/audio/portaudio_stream.cpp", "AudioStream::start"),
        ("src/audio/pybind_audio.cpp", "PYBIND11_MODULE(audio_module"),
        ("CMakeLists.txt", "PORTAUDIO"),
        ("CMakeLists.txt", "cuda_source_injection"),
        ("CMakeLists.txt", "cuda_listener"),
    ]
    
    task4_2_test_file = "tests/fdtd/test_audio_stream.py"
    
    for filepath in task4_2_files:
        max_score += 1
        exists, error = check_file_exists(filepath)
        if exists:
            score += 1
            results.append(("OK", filepath, "存在"))
            print(f"  [OK] {filepath}")
        else:
            results.append(("NG", filepath, error))
            print(f"  [NG] {filepath}: {error}")
    
    for filepath, pattern in task4_2_patterns:
        max_score += 1
        found, error = check_file_contains(filepath, pattern)
        if found:
            score += 1
            results.append(("OK", f"{filepath}:{pattern}", "含まれている"))
            print(f"  [OK] {filepath} contains '{pattern}'")
        else:
            results.append(("NG", f"{filepath}:{pattern}", error))
            print(f"  [NG] {filepath}: {error}")
    
    max_score += 1
    exists, error = check_file_exists(task4_2_test_file)
    if exists:
        score += 1
        results.append(("OK", task4_2_test_file, "存在"))
        print(f"  [OK] {task4_2_test_file}")
    else:
        results.append(("NG", task4_2_test_file, error))
        print(f"  [NG] {task4_2_test_file}: {error}")
    
    # Task 4.3: エンドツーエンド統合テスト
    print("\n[Task 4.3] エンドツーエンド統合テスト")
    print("-" * 60)
    
    task4_3_files = [
        "tests/fdtd/test_end_to_end_phase4.py",
        "demo_phase4_end_to_end.py",
        "PHASE4_COMPLETION_REPORT.md",
    ]
    
    for filepath in task4_3_files:
        max_score += 1
        exists, error = check_file_exists(filepath)
        if exists:
            score += 1
            results.append(("OK", filepath, "存在"))
            print(f"  [OK] {filepath}")
        else:
            results.append(("NG", filepath, error))
            print(f"  [NG] {filepath}: {error}")
    
    # チェックリストの確認
    print("\n[ドキュメント] チェックリスト")
    print("-" * 60)
    
    checklist_file = "PHASE4_VERIFICATION_CHECKLIST.md"
    max_score += 1
    exists, error = check_file_exists(checklist_file)
    if exists:
        score += 1
        results.append(("OK", checklist_file, "存在"))
        print(f"  [OK] {checklist_file}")
    else:
        results.append(("NG", checklist_file, error))
        print(f"  [NG] {checklist_file}: {error}")
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("チェック結果サマリー")
    print("=" * 60)
    
    passed = sum(1 for r in results if r[0] == "OK")
    failed = sum(1 for r in results if r[0] == "NG")
    
    print(f"[OK] パス: {passed}/{len(results)}")
    print(f"[NG] 失敗: {failed}/{len(results)}")
    print(f"スコア: {score}/{max_score} ({score*100//max_score if max_score > 0 else 0}%)")
    
    if failed > 0:
        print("\n失敗した項目:")
        for status, item, error in results:
            if status == "NG":
                print(f"  [NG] {item}: {error}")
    
    # 完成度判定
    completion_rate = score * 100 / max_score if max_score > 0 else 0
    print("\n" + "=" * 60)
    print("完成度判定")
    print("=" * 60)
    
    if completion_rate >= 90:
        print("[OK] 完成度: 優秀 (90%以上)")
        print("  Phase 4の実装はほぼ完了しています。")
    elif completion_rate >= 70:
        print("[OK] 完成度: 良好 (70-89%)")
        print("  Phase 4の主要な実装は完了しています。")
    elif completion_rate >= 50:
        print("[WARNING] 完成度: やや不足 (50-69%)")
        print("  Phase 4の実装が部分的に完了しています。")
    else:
        print("[NG] 完成度: 不足 (50%未満)")
        print("  Phase 4の実装が不完全です。")
    
    # 次のステップ
    print("\n次のステップ:")
    if completion_rate >= 70:
        print("  1. ビルドを実行: cd build && cmake .. -DCMAKE_BUILD_TYPE=Release && cmake --build . --config Release")
        print("  2. テストを実行: uv run pytest tests/fdtd/test_phase4_integration.py -v")
        print("  3. デモを実行: uv run python demo_phase4_end_to_end.py")
    else:
        print("  1. 失敗した項目を確認してください")
        print("  2. 不足しているファイルやパターンを実装してください")
    
    return 0 if completion_rate >= 70 else 1

if __name__ == "__main__":
    sys.exit(main())

