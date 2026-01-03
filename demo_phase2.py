"""
Phase 2: 幾何学処理モジュールのデモ

SDF生成とIBM境界ノード分類の可視化
"""

import numpy as np
import matplotlib.pyplot as plt
from mpl_toolkits.mplot3d import Axes3D
import sys
import os

# geometry_moduleをインポート
try:
    import geometry_module
except ImportError as e:
    print("Error: geometry_module not found.")
    print(f"Python executable: {sys.executable}")
    print(f"Python version: {sys.version}")
    print(f"PYTHONPATH: {os.environ.get('PYTHONPATH', 'NOT SET')}")
    print(f"sys.path: {sys.path}")
    
    # Pythonバージョン不一致のチェック
    python_version = f"{sys.version_info.major}.{sys.version_info.minor}"
    if python_version != "3.10":
        print(f"\nWARNING: Python version mismatch!")
        print(f"   Current Python: {python_version}")
        print(f"   Built module: Python 3.10 (cp310)")
        print(f"\n   Solution: Use Python 3.10 to run this script:")
        print(f"   python demo_phase2.py  # Use system Python 3.10")
        print(f"   OR rebuild for Python {python_version}:")
        print(f"   cd build")
        print(f"   cmake .. -DPython3_EXECUTABLE=\"{sys.executable}\"")
        print(f"   cmake --build . --config Release")
    else:
        print("\nPlease build the C++ extension first:")
        print("  mkdir build && cd build")
        print("  cmake ..")
        print("  cmake --build .")
        print("\nThen add the build directory to PYTHONPATH:")
        print("  export PYTHONPATH=$PWD/build:$PYTHONPATH  # Linux/WSL2")
        print("  $env:PYTHONPATH=\"$PWD\\build;$env:PYTHONPATH\"  # Windows PowerShell")
    sys.exit(1)


def demo_sphere_sdf():
    """球面SDFの生成と可視化"""
    print("=" * 60)
    print("Demo 1: 球面SDF生成")
    print("=" * 60)
    
    # パラメータ設定
    center = np.array([0.0, 0.0, 0.0])
    radius = 1.0
    grid_size = np.array([50, 50, 50], dtype=np.int32)
    grid_spacing = np.array([0.1, 0.1, 0.1])
    grid_origin = np.array([-2.5, -2.5, -2.5])
    
    print(f"球の中心: {center}")
    print(f"球の半径: {radius} m")
    print(f"グリッドサイズ: {grid_size}")
    print(f"グリッド間隔: {grid_spacing} m")
    print(f"グリッド原点: {grid_origin} m")
    
    # SDF生成
    print("\nSDF生成中...")
    sdf_grid = geometry_module.generate_sphere_sdf(
        center, radius, grid_size, grid_spacing, grid_origin
    )
    
    print(f"SDFグリッド形状: {sdf_grid.shape}")
    print(f"SDF値の範囲: [{sdf_grid.min():.3f}, {sdf_grid.max():.3f}]")
    
    # 可視化: 中央スライス
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # XY平面（Z=中心）
    z_center = grid_size[2] // 2
    axes[0].imshow(sdf_grid[z_center, :, :], origin='lower', cmap='RdYlBu')
    axes[0].set_title(f'XY平面 (Z={z_center})')
    axes[0].set_xlabel('X')
    axes[0].set_ylabel('Y')
    plt.colorbar(axes[0].images[0], ax=axes[0], label='SDF値')
    
    # XZ平面（Y=中心）
    y_center = grid_size[1] // 2
    axes[1].imshow(sdf_grid[:, y_center, :], origin='lower', cmap='RdYlBu')
    axes[1].set_title(f'XZ平面 (Y={y_center})')
    axes[1].set_xlabel('X')
    axes[1].set_ylabel('Z')
    plt.colorbar(axes[1].images[0], ax=axes[1], label='SDF値')
    
    # YZ平面（X=中心）
    x_center = grid_size[0] // 2
    axes[2].imshow(sdf_grid[:, :, x_center], origin='lower', cmap='RdYlBu')
    axes[2].set_title(f'YZ平面 (X={x_center})')
    axes[2].set_xlabel('Y')
    axes[2].set_ylabel('Z')
    plt.colorbar(axes[2].images[0], ax=axes[2], label='SDF値')
    
    plt.tight_layout()
    plt.savefig('sphere_sdf_demo.png', dpi=150)
    print("\n可視化を保存: sphere_sdf_demo.png")
    
    return sdf_grid, grid_size, grid_spacing


def demo_boundary_classification(sdf_grid, grid_size, grid_spacing):
    """境界ノード分類の可視化"""
    print("\n" + "=" * 60)
    print("Demo 2: IBM境界ノード分類")
    print("=" * 60)
    
    # 境界分類
    print("境界ノード分類中...")
    boundary_mask, normal_vectors = geometry_module.classify_boundary_nodes(
        sdf_grid, grid_size, grid_spacing
    )
    
    num_boundary = np.sum(boundary_mask)
    total_cells = np.prod(grid_size)
    print(f"境界セル数: {num_boundary} / {total_cells} ({100*num_boundary/total_cells:.2f}%)")
    
    # 可視化: 境界マスク
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    z_center = grid_size[2] // 2
    y_center = grid_size[1] // 2
    x_center = grid_size[0] // 2
    
    # XY平面
    axes[0].imshow(boundary_mask[z_center, :, :], origin='lower', cmap='gray')
    axes[0].set_title(f'境界マスク: XY平面 (Z={z_center})')
    axes[0].set_xlabel('X')
    axes[0].set_ylabel('Y')
    
    # XZ平面
    axes[1].imshow(boundary_mask[:, y_center, :], origin='lower', cmap='gray')
    axes[1].set_title(f'境界マスク: XZ平面 (Y={y_center})')
    axes[1].set_xlabel('X')
    axes[1].set_ylabel('Z')
    
    # YZ平面
    axes[2].imshow(boundary_mask[:, :, x_center], origin='lower', cmap='gray')
    axes[2].set_title(f'境界マスク: YZ平面 (X={x_center})')
    axes[2].set_xlabel('Y')
    axes[2].set_ylabel('Z')
    
    plt.tight_layout()
    plt.savefig('boundary_mask_demo.png', dpi=150)
    print("可視化を保存: boundary_mask_demo.png")
    
    # 可視化: 法線ベクトル（2D投影）
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))
    
    # XY平面の法線ベクトル（Z成分を無視）
    z_center = grid_size[2] // 2
    boundary_xy = boundary_mask[z_center, :, :]
    normal_xy = normal_vectors[z_center, :, :, :2]  # X, Y成分のみ
    
    # サブサンプリング（可視化を簡潔に）
    step = 3
    y_indices = np.arange(0, grid_size[1], step)
    x_indices = np.arange(0, grid_size[0], step)
    
    Y, X = np.meshgrid(y_indices, x_indices)
    U = np.zeros_like(X, dtype=float)
    V = np.zeros_like(Y, dtype=float)
    
    for i, x in enumerate(x_indices):
        for j, y in enumerate(y_indices):
            if boundary_xy[y, x]:
                U[i, j] = normal_xy[y, x, 0]
                V[i, j] = normal_xy[y, x, 1]
    
    axes[0].quiver(X, Y, U, V, scale=10, width=0.003)
    axes[0].set_title(f'法線ベクトル: XY平面 (Z={z_center})')
    axes[0].set_xlabel('X')
    axes[0].set_ylabel('Y')
    axes[0].set_aspect('equal')
    
    # XZ平面の法線ベクトル（Y成分を無視）
    y_center = grid_size[1] // 2
    boundary_xz = boundary_mask[:, y_center, :]
    # normal_vectorsの形状は(nz, ny, nx, 3)
    # XZ平面では: normal_vectors[:, y_center, :, :] -> (nz, nx, 3)
    # X, Z成分のみを取得
    normal_xz_slice = normal_vectors[:, y_center, :, :]  # (nz, nx, 3)
    normal_xz = np.stack([normal_xz_slice[:, :, 0], normal_xz_slice[:, :, 2]], axis=2)  # (nz, nx, 2)
    
    z_indices = np.arange(0, grid_size[2], step)
    x_indices = np.arange(0, grid_size[0], step)
    
    Z, X = np.meshgrid(z_indices, x_indices)
    U = np.zeros_like(X, dtype=float)
    W = np.zeros_like(Z, dtype=float)
    
    for i, x in enumerate(x_indices):
        for k, z in enumerate(z_indices):
            if boundary_xz[z, x]:
                # normal_xzの形状は(nz, nx, 2)
                U[i, k] = normal_xz[z, x, 0]
                W[i, k] = normal_xz[z, x, 1]
    
    axes[1].quiver(X, Z, U, W, scale=10, width=0.003)
    axes[1].set_title(f'法線ベクトル: XZ平面 (Y={y_center})')
    axes[1].set_xlabel('X')
    axes[1].set_ylabel('Z')
    axes[1].set_aspect('equal')
    
    # YZ平面の法線ベクトル（X成分を無視）
    x_center = grid_size[0] // 2
    boundary_yz = boundary_mask[:, :, x_center]
    # normal_vectorsの形状は(nz, ny, nx, 3)
    # YZ平面では: normal_vectors[:, :, x_center, :] -> (nz, ny, 3)
    # Y, Z成分のみを取得
    normal_yz_slice = normal_vectors[:, :, x_center, :]  # (nz, ny, 3)
    normal_yz = np.stack([normal_yz_slice[:, :, 1], normal_yz_slice[:, :, 2]], axis=2)  # (nz, ny, 2)
    
    z_indices = np.arange(0, grid_size[2], step)
    y_indices = np.arange(0, grid_size[1], step)
    
    Z, Y = np.meshgrid(z_indices, y_indices)
    V = np.zeros_like(Y, dtype=float)
    W = np.zeros_like(Z, dtype=float)
    
    for j, y in enumerate(y_indices):
        for k, z in enumerate(z_indices):
            if boundary_yz[z, y]:
                # normal_yzの形状は(nz, ny, 2)
                V[j, k] = normal_yz[z, y, 0]
                W[j, k] = normal_yz[z, y, 1]
    
    axes[2].quiver(Y, Z, V, W, scale=10, width=0.003)
    axes[2].set_title(f'法線ベクトル: YZ平面 (X={x_center})')
    axes[2].set_xlabel('Y')
    axes[2].set_ylabel('Z')
    axes[2].set_aspect('equal')
    
    plt.tight_layout()
    plt.savefig('normal_vectors_demo.png', dpi=150)
    print("可視化を保存: normal_vectors_demo.png")
    
    return boundary_mask, normal_vectors


def demo_bottle_profile():
    """瓶の断面プロファイルからのSDF生成（将来の拡張）"""
    print("\n" + "=" * 60)
    print("Demo 3: 瓶の断面プロファイルからのSDF生成")
    print("=" * 60)
    print("（このデモは将来の拡張として実装予定）")
    print("=" * 60)


def main():
    """メインデモ"""
    print("Phase 2: 幾何学処理モジュールのデモ")
    print("=" * 60)
    
    # Demo 1: 球面SDF生成
    sdf_grid, grid_size, grid_spacing = demo_sphere_sdf()
    
    # Demo 2: 境界ノード分類
    boundary_mask, normal_vectors = demo_boundary_classification(
        sdf_grid, grid_size, grid_spacing
    )
    
    # Demo 3: 瓶のプロファイル（将来の拡張）
    demo_bottle_profile()
    
    print("\n" + "=" * 60)
    print("デモ完了!")
    print("=" * 60)
    print("\n生成されたファイル:")
    print("  - sphere_sdf_demo.png: 球面SDFの可視化")
    print("  - boundary_mask_demo.png: 境界マスクの可視化")
    print("  - normal_vectors_demo.png: 法線ベクトルの可視化")


if __name__ == "__main__":
    main()

