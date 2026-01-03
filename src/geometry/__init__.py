"""
Phase 2: 幾何学処理モジュール

SDF生成とIBM境界ノード分類のPythonインターフェース
"""

# geometry_moduleはC++拡張モジュール（ビルド後に利用可能）
try:
    from . import geometry_module
    __all__ = ['geometry_module']
except ImportError:
    # ビルドされていない場合
    __all__ = []
    import warnings
    warnings.warn(
        "geometry_module not found. Please build the C++ extension first:\n"
        "  mkdir build && cd build\n"
        "  cmake ..\n"
        "  cmake --build .",
        ImportWarning
    )

