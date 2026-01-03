# PortAudio自動インストールスクリプト

Write-Host "========================================" -ForegroundColor Cyan
Write-Host "PortAudio 自動インストールスクリプト" -ForegroundColor Cyan
Write-Host "========================================" -ForegroundColor Cyan

# vcpkgのパスを検出
$vcpkgPath = $null

if ($env:VCPKG_ROOT) {
    $vcpkgPath = $env:VCPKG_ROOT
    Write-Host "[OK] 環境変数 VCPKG_ROOT から検出: $vcpkgPath" -ForegroundColor Green
} elseif (Test-Path "C:\Users\$env:USERNAME\vcpkg\vcpkg.exe") {
    $vcpkgPath = "C:\Users\$env:USERNAME\vcpkg"
    Write-Host "[OK] 標準パスから検出: $vcpkgPath" -ForegroundColor Green
} elseif (Test-Path "C:\vcpkg\vcpkg.exe") {
    $vcpkgPath = "C:\vcpkg"
    Write-Host "[OK] 標準パスから検出: $vcpkgPath" -ForegroundColor Green
} else {
    Write-Host "[NG] vcpkgが見つかりません" -ForegroundColor Red
    Write-Host "vcpkgをインストールしてください: https://github.com/microsoft/vcpkg" -ForegroundColor Yellow
    exit 1
}

$vcpkgExe = Join-Path $vcpkgPath "vcpkg.exe"

if (-not (Test-Path $vcpkgExe)) {
    Write-Host "[NG] vcpkg.exeが見つかりません: $vcpkgExe" -ForegroundColor Red
    exit 1
}

# PortAudioが既にインストールされているか確認
Write-Host "`n[1] PortAudioのインストール状態を確認..." -ForegroundColor Cyan
$portaudioInstalled = & $vcpkgExe list portaudio:x64-windows 2>&1 | Select-String -Pattern "portaudio"

if ($portaudioInstalled) {
    Write-Host "[OK] PortAudioは既にインストールされています" -ForegroundColor Green
    Write-Host "  $portaudioInstalled"
    
    # ファイルの存在確認
    $includePath = Join-Path $vcpkgPath "installed\x64-windows\include\portaudio.h"
    $libPath = Get-ChildItem (Join-Path $vcpkgPath "installed\x64-windows\lib\portaudio*.lib") -ErrorAction SilentlyContinue
    
    if (Test-Path $includePath) {
        Write-Host "[OK] ヘッダーファイル: $includePath" -ForegroundColor Green
    } else {
        Write-Host "[WARNING] ヘッダーファイルが見つかりません: $includePath" -ForegroundColor Yellow
    }
    
    if ($libPath) {
        Write-Host "[OK] ライブラリファイル: $($libPath.FullName)" -ForegroundColor Green
    } else {
        Write-Host "[WARNING] ライブラリファイルが見つかりません" -ForegroundColor Yellow
    }
} else {
    Write-Host "[INFO] PortAudioがインストールされていません。インストールを開始します..." -ForegroundColor Yellow
    
    Write-Host "`n[2] PortAudioをインストール中..." -ForegroundColor Cyan
    Write-Host "これには数分かかる場合があります..." -ForegroundColor Yellow
    
    $installResult = & $vcpkgExe install portaudio:x64-windows 2>&1
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "[OK] PortAudioのインストールが完了しました" -ForegroundColor Green
    } else {
        Write-Host "[NG] PortAudioのインストールに失敗しました" -ForegroundColor Red
        Write-Host $installResult
        exit 1
    }
}

# インストール後の確認
Write-Host "`n[3] インストール後の確認..." -ForegroundColor Cyan
$includePath = Join-Path $vcpkgPath "installed\x64-windows\include\portaudio.h"
$libPath = Get-ChildItem (Join-Path $vcpkgPath "installed\x64-windows\lib\portaudio*.lib") -ErrorAction SilentlyContinue

if (Test-Path $includePath) {
    Write-Host "[OK] ヘッダーファイル: $includePath" -ForegroundColor Green
} else {
    Write-Host "[NG] ヘッダーファイルが見つかりません" -ForegroundColor Red
    exit 1
}

if ($libPath) {
    Write-Host "[OK] ライブラリファイル: $($libPath.FullName)" -ForegroundColor Green
} else {
    Write-Host "[NG] ライブラリファイルが見つかりません" -ForegroundColor Red
    exit 1
}

Write-Host "`n========================================" -ForegroundColor Cyan
Write-Host "PortAudio セットアップ完了" -ForegroundColor Green
Write-Host "========================================" -ForegroundColor Cyan
Write-Host "`n次のステップ:" -ForegroundColor Yellow
Write-Host "1. CMakeを再実行: cd build && cmake .. -DCMAKE_BUILD_TYPE=Release -DVCPKG_ROOT=`"$vcpkgPath`"" -ForegroundColor White
Write-Host "2. ビルド: cmake --build . --config Release" -ForegroundColor White

# VCPKG_ROOT環境変数を設定（このセッションのみ）
$env:VCPKG_ROOT = $vcpkgPath
Write-Host "`n[INFO] このセッションのVCPKG_ROOTを設定しました: $vcpkgPath" -ForegroundColor Cyan

