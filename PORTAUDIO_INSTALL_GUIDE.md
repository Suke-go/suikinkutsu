# PortAudioインストールガイド

`audio_module`を使用するには、PortAudioライブラリが必要です。これは**オプション機能**です。

## 重要事項

⚠️ **Phase 4の主要機能（ソフトソース注入など）は、PortAudioなしでも正常に動作します。**

`audio_module`は以下の場合のみ必要です:
- リアルタイムオーディオ出力が必要な場合
- 実際に音を聞きたい場合

## Windowsでのインストール方法

### 方法1: vcpkgを使用（推奨）

```powershell
# vcpkgがインストールされている場合
vcpkg install portaudio:x64-windows

# CMakeビルド時にvcpkgツールチェーンを指定
cd build
cmake .. -DCMAKE_TOOLCHAIN_FILE=[vcpkg root]/scripts/buildsystems/vcpkg.cmake
cmake --build . --config Release
```

### 方法2: 手動ビルド

1. PortAudioソースをダウンロード: http://files.portaudio.com/download.html
2. Visual Studioでビルド
3. ヘッダーファイルとライブラリを配置:
   ```
   external/portaudio/
     include/
       portaudio.h
     lib/
       portaudio_x64.lib
   ```

4. CMakeLists.txtでパスを指定するか、環境変数を設定

### 方法3: バイナリパッケージを使用

Windows用のPortAudioバイナリをダウンロードして配置。

## インストール後の確認

```bash
cd build
cmake .. -DCMAKE_BUILD_TYPE=Release
```

出力に以下が表示されれば成功:
```
-- PortAudio found:
--   Include: [パス]
--   Library: [パス]
-- FDTD Python binding module will be built
-- AudioStream library will be built
```

## インストールしない場合

PortAudioをインストールしない場合:
- ✅ Phase 4の主要機能（ソフトソース注入）は**正常に動作**
- ✅ `fdtd_module`は**正常に使用可能**
- ❌ `audio_module`はビルドされない（**正常な動作**）
- ❌ リアルタイムオーディオ出力は使用不可

## トラブルシューティング

### CMakeでPortAudioが見つからない

1. パスの確認:
   ```powershell
   # vcpkgの場合
   echo $env:VCPKG_ROOT
   ```

2. CMakeLists.txtの検索パスを確認:
   - `external/portaudio/include`
   - `C:/vcpkg/installed/x64-windows/include`

3. 環境変数の設定:
   ```powershell
   $env:PORTAUDIO_INCLUDE_DIR="C:\path\to\portaudio\include"
   $env:PORTAUDIO_LIBRARY="C:\path\to\portaudio\lib\portaudio_x64.lib"
   ```

### ビルドエラー

- PortAudioのバージョン: v19.7.0以降を推奨
- アーキテクチャの一致: x64ビルドにはx64版のPortAudioが必要

## 参考

- PortAudio公式サイト: http://www.portaudio.com/
- vcpkg PortAudioパッケージ: https://github.com/microsoft/vcpkg/tree/master/ports/portaudio

