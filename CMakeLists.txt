cmake_minimum_required(VERSION 3.20)
project(suikinkutsu LANGUAGES CXX CUDA)

# C++標準設定
set(CMAKE_CXX_STANDARD 17)
set(CMAKE_CXX_STANDARD_REQUIRED ON)
set(CMAKE_CXX_EXTENSIONS OFF)

# CUDA設定
enable_language(CUDA)

# CUDA Toolkitの検出（CMake 3.18以降）
find_package(CUDAToolkit QUIET)
if(CUDAToolkit_FOUND)
    message(STATUS "Found CUDA Toolkit: ${CUDAToolkit_VERSION}")
else()
    message(WARNING "CUDAToolkit not found, but CUDA language is enabled")
endif()

# CUDAアーキテクチャの設定（RTX 4060: Compute Capability 8.9）
set(CMAKE_CUDA_ARCHITECTURES "89")

# CUDAの最適化設定
set(CMAKE_CUDA_SEPARABLE_COMPILATION ON)

# ビルドタイプの設定
if(NOT CMAKE_BUILD_TYPE)
    set(CMAKE_BUILD_TYPE Release)
endif()

# コンパイラフラグ
if(MSVC)
    add_compile_options("$<$<COMPILE_LANGUAGE:CXX>:/utf-8>")
    set(CMAKE_CUDA_FLAGS "${CMAKE_CUDA_FLAGS} -Xcompiler=/utf-8")
    if(CMAKE_BUILD_TYPE STREQUAL "Release")
        set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} /O2 /DNDEBUG")
    elseif(CMAKE_BUILD_TYPE STREQUAL "Debug")
        set(CMAKE_CXX_FLAGS_DEBUG "${CMAKE_CXX_FLAGS_DEBUG} /Zi /Od")
    endif()
endif()

if(CMAKE_BUILD_TYPE STREQUAL "Release")
    if(NOT MSVC)
        set(CMAKE_CXX_FLAGS_RELEASE "${CMAKE_CXX_FLAGS_RELEASE} -O3 -DNDEBUG")
    endif()
    set(CMAKE_CUDA_FLAGS_RELEASE "${CMAKE_CUDA_FLAGS_RELEASE} -O3 -DNDEBUG --use_fast_math")
elseif(CMAKE_BUILD_TYPE STREQUAL "Debug")
    if(NOT MSVC)
        set(CMAKE_CXX_FLAGS_DEBUG "${CMAKE_CXX_FLAGS_DEBUG} -g -O0")
    endif()
    set(CMAKE_CUDA_FLAGS_DEBUG "${CMAKE_CUDA_FLAGS_DEBUG} -g -O0 -G")
endif()

# インクルードディレクトリ
include_directories(${CMAKE_SOURCE_DIR}/src)

# ============================================================================
# Phase 2: 幾何学処理モジュールの依存関係
# ============================================================================

# Eigen (ヘッダーのみ、submodule、find_package、またはFetchContent)
set(EIGEN_FOUND FALSE)
set(EIGEN_INCLUDE_DIR "")

# 1. まずsubmoduleをチェック
if(EXISTS ${CMAKE_SOURCE_DIR}/external/eigen/Eigen/Core)
    set(EIGEN_INCLUDE_DIR ${CMAKE_SOURCE_DIR}/external/eigen)
    set(EIGEN_FOUND TRUE)
    message(STATUS "Using Eigen from submodule: ${EIGEN_INCLUDE_DIR}")
else()
    # 2. システムパッケージをチェック
    find_package(Eigen3 QUIET)
    if(Eigen3_FOUND)
        set(EIGEN_INCLUDE_DIR ${EIGEN3_INCLUDE_DIR})
        set(EIGEN_FOUND TRUE)
        message(STATUS "Using Eigen from system: ${EIGEN_INCLUDE_DIR}")
    else()
        # 3. 一般的な場所を検索
        find_path(EIGEN3_INCLUDE_DIR Eigen/Core
            PATHS
            /usr/include/eigen3
            /usr/local/include/eigen3
            C:/vcpkg/installed/x64-windows/include/eigen3
            C:/vcpkg/installed/x86-windows/include/eigen3
            ${CMAKE_SOURCE_DIR}/external/eigen
        )
        if(EIGEN3_INCLUDE_DIR)
            set(EIGEN_INCLUDE_DIR ${EIGEN3_INCLUDE_DIR})
            set(EIGEN_FOUND TRUE)
            message(STATUS "Found Eigen at: ${EIGEN_INCLUDE_DIR}")
        else()
            # 4. FetchContentで自動ダウンロード
            message(STATUS "Eigen not found in system, downloading via FetchContent...")
            include(FetchContent)
            FetchContent_Declare(
                eigen
                GIT_REPOSITORY https://gitlab.com/libeigen/eigen.git
                GIT_TAG 3.4.0
            )
            FetchContent_MakeAvailable(eigen)
            if(TARGET eigen)
                get_target_property(EIGEN_INCLUDE_DIR eigen INTERFACE_INCLUDE_DIRECTORIES)
                if(EIGEN_INCLUDE_DIR)
                    list(GET EIGEN_INCLUDE_DIR 0 EIGEN_INCLUDE_DIR)
                endif()
            endif()
            if(EXISTS ${CMAKE_SOURCE_DIR}/build/_deps/eigen-src/Eigen/Core)
                set(EIGEN_INCLUDE_DIR ${CMAKE_SOURCE_DIR}/build/_deps/eigen-src)
                set(EIGEN_FOUND TRUE)
                message(STATUS "Using Eigen from FetchContent: ${EIGEN_INCLUDE_DIR}")
            else()
                message(FATAL_ERROR "Failed to download Eigen. Please add it as submodule or install system package.")
            endif()
        endif()
    endif()
endif()

# インクルードディレクトリを設定
if(EIGEN_FOUND AND EIGEN_INCLUDE_DIR)
    include_directories(${EIGEN_INCLUDE_DIR})
    message(STATUS "Eigen include directory: ${EIGEN_INCLUDE_DIR}")
else()
    message(FATAL_ERROR "Eigen is required but not found. Please add it as submodule or install system package.")
endif()

# libigl (submoduleまたはfind_package)
if(EXISTS ${CMAKE_SOURCE_DIR}/external/libigl/CMakeLists.txt)
    add_subdirectory(external/libigl)
    message(STATUS "Using libigl from submodule: ${CMAKE_SOURCE_DIR}/external/libigl")
else()
    find_package(libigl QUIET)
    if(libigl_FOUND)
        message(STATUS "Using libigl from system")
    else()
        message(WARNING "libigl not found. Please add it as submodule.")
    endif()
endif()

# pybind11 (Pythonバインディング用)
include(FetchContent)
FetchContent_Declare(
    pybind11
    GIT_REPOSITORY https://github.com/pybind/pybind11.git
    GIT_TAG v2.11.1
)
FetchContent_MakeAvailable(pybind11)

# ============================================================================
# Phase 4: PortAudioライブラリの検出
# ============================================================================

# PortAudioの検出
set(PORTAUDIO_FOUND FALSE)
set(PORTAUDIO_INCLUDE_DIR "")
set(PORTAUDIO_LIBRARY "")

# まず、プロジェクトローカルのvcpkg_installedディレクトリをチェック
set(LOCAL_VCPKG_INSTALLED_DIR "${CMAKE_SOURCE_DIR}/vcpkg_installed")
if(EXISTS "${LOCAL_VCPKG_INSTALLED_DIR}/x64-windows/share/portaudio/portaudioConfig.cmake")
    # vcpkg_installedディレクトリにportaudioConfig.cmakeがある場合、それを使用
    set(portaudio_DIR "${LOCAL_VCPKG_INSTALLED_DIR}/x64-windows/share/portaudio")
    find_package(portaudio CONFIG QUIET)
    if(portaudio_FOUND)
        set(PORTAUDIO_FOUND TRUE)
        get_target_property(PORTAUDIO_INCLUDE_DIR portaudio INTERFACE_INCLUDE_DIRECTORIES)
        # DLLのパスを取得（ログ用）
        get_target_property(PORTAUDIO_DLL_PATH portaudio IMPORTED_LOCATION_RELEASE)
        if(NOT PORTAUDIO_DLL_PATH)
            get_target_property(PORTAUDIO_DLL_PATH portaudio IMPORTED_LOCATION)
        endif()
        # ライブラリファイル（.lib）のパスを取得
        get_target_property(PORTAUDIO_LIBRARY portaudio IMPORTED_IMPLIB_RELEASE)
        if(NOT PORTAUDIO_LIBRARY)
            get_target_property(PORTAUDIO_LIBRARY portaudio IMPORTED_IMPLIB)
        endif()
        # DLLのパスが直接取得できた場合は、それをPORTAUDIO_DLL_PATHとして保存
        if(PORTAUDIO_DLL_PATH AND EXISTS "${PORTAUDIO_DLL_PATH}")
            set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_DLL_PATH}" CACHE INTERNAL "PortAudio DLL location")
        endif()
        message(STATUS "PortAudio found via vcpkg_installed Config: ${PORTAUDIO_INCLUDE_DIR}")
    endif()
endif()

# vcpkgのパスを検出（環境変数がない場合でも自動検出）
if(NOT PORTAUDIO_FOUND AND NOT DEFINED VCPKG_ROOT)
    # 一般的なvcpkgのインストールパスをチェック
    if(EXISTS "C:/Users/kosuk/vcpkg")
        set(VCPKG_ROOT "C:/Users/kosuk/vcpkg")
    elseif(EXISTS "C:/vcpkg")
        set(VCPKG_ROOT "C:/vcpkg")
    elseif(EXISTS "$ENV{USERPROFILE}/vcpkg")
        set(VCPKG_ROOT "$ENV{USERPROFILE}/vcpkg")
    endif()
endif()

# vcpkgを使用している場合
if(NOT PORTAUDIO_FOUND AND ((EXISTS ${CMAKE_TOOLCHAIN_FILE}) OR (DEFINED VCPKG_ROOT)))
    # vcpkgのインストール済みディレクトリを検索（x64-windows または x64-windows-static）
    if(DEFINED VCPKG_ROOT)
        set(VCPKG_INSTALLED_DIR "${VCPKG_ROOT}/installed")
        # x64-windows と x64-windows-static の両方をチェック
        if(EXISTS "${VCPKG_INSTALLED_DIR}/x64-windows")
            set(VCPKG_TRIPLET "x64-windows")
        elseif(EXISTS "${VCPKG_INSTALLED_DIR}/x64-windows-static")
            set(VCPKG_TRIPLET "x64-windows-static")
        endif()
    endif()
    
    find_path(PORTAUDIO_INCLUDE_DIR portaudio.h
        PATHS 
        ${LOCAL_VCPKG_INSTALLED_DIR}/x64-windows/include
        ${VCPKG_INSTALLED_DIR}/${VCPKG_TRIPLET}/include
        ${CMAKE_SOURCE_DIR}/external/portaudio/include
        ${VCPKG_ROOT}/installed/x64-windows/include
        ${VCPKG_ROOT}/installed/x64-windows-static/include
        C:/vcpkg/installed/x64-windows/include
        C:/Users/kosuk/vcpkg/installed/x64-windows/include
        ENV{VCPKG_ROOT}/installed/x64-windows/include
    )
    
    find_library(PORTAUDIO_LIBRARY
        NAMES portaudio portaudio_static
        PATHS 
        ${LOCAL_VCPKG_INSTALLED_DIR}/x64-windows/lib
        ${VCPKG_INSTALLED_DIR}/${VCPKG_TRIPLET}/lib
        ${CMAKE_SOURCE_DIR}/external/portaudio/lib
        ${VCPKG_ROOT}/installed/x64-windows/lib
        ${VCPKG_ROOT}/installed/x64-windows-static/lib
        C:/vcpkg/installed/x64-windows/lib
        C:/Users/kosuk/vcpkg/installed/x64-windows/lib
        ENV{VCPKG_ROOT}/installed/x64-windows/lib
    )
endif()

# システムパッケージもチェック（Linux/Macの場合）
if(NOT PORTAUDIO_INCLUDE_DIR)
    find_path(PORTAUDIO_INCLUDE_DIR portaudio.h
        PATHS
        /usr/include
        /usr/local/include
        /opt/local/include
    )
endif()

if(NOT PORTAUDIO_LIBRARY)
    find_library(PORTAUDIO_LIBRARY
        NAMES portaudio portaudio_static
        PATHS
        /usr/lib
        /usr/local/lib
        /opt/local/lib
    )
endif()

# pkg-configを使用（Linux/Macの場合）
if(NOT PORTAUDIO_FOUND)
    find_package(PkgConfig QUIET)
    if(PKG_CONFIG_FOUND)
        pkg_check_modules(PORTAUDIO_PKG QUIET portaudio-2.0)
        if(PORTAUDIO_PKG_FOUND)
            set(PORTAUDIO_INCLUDE_DIR ${PORTAUDIO_PKG_INCLUDE_DIRS})
            set(PORTAUDIO_LIBRARY ${PORTAUDIO_PKG_LIBRARIES})
            set(PORTAUDIO_FOUND TRUE)
        endif()
    endif()
endif()

# PortAudioが見つかったか確認
# portaudioターゲットが見つかった場合、PORTAUDIO_LIBRARYが設定されていなくてもOK
if(PORTAUDIO_INCLUDE_DIR AND (PORTAUDIO_LIBRARY OR TARGET portaudio))
    if(NOT PORTAUDIO_FOUND)
        set(PORTAUDIO_FOUND TRUE)
    endif()
    message(STATUS "PortAudio found:")
    message(STATUS "  Include: ${PORTAUDIO_INCLUDE_DIR}")
    if(PORTAUDIO_LIBRARY)
        message(STATUS "  Library: ${PORTAUDIO_LIBRARY}")
    elseif(TARGET portaudio)
        message(STATUS "  Library: portaudio target")
    endif()
    if(DEFINED PORTAUDIO_DLL_LOCATION)
        message(STATUS "  DLL: ${PORTAUDIO_DLL_LOCATION}")
    endif()
else()
    if(NOT PORTAUDIO_FOUND)
        message(STATUS "PortAudio not found - Phase 4 audio features will be disabled")
        message(STATUS "  Install PortAudio via vcpkg: vcpkg install portaudio:x64-windows")
        message(STATUS "  Or build manually and set PORTAUDIO_INCLUDE_DIR and PORTAUDIO_LIBRARY")
    endif()
endif()

# Python設定
find_package(Python3 COMPONENTS Interpreter Development REQUIRED)
pybind11_add_module(geometry_module
    src/geometry/pybind_sdf.cpp
    src/geometry/pybind_ibm.cpp
)

# 幾何学処理モジュールのソースファイル
set(GEOMETRY_SOURCES
    src/geometry/sdf_generation.cpp
    src/geometry/ibm_boundary.cpp
)

set(GEOMETRY_HEADERS
    src/geometry/sdf_generation.h
    src/geometry/ibm_boundary.h
)

# 幾何学処理ライブラリの作成
add_library(geometry_lib STATIC
    ${GEOMETRY_SOURCES}
    ${GEOMETRY_HEADERS}
)

# 幾何学処理ライブラリのリンク
# Eigenはヘッダーのみなので、ターゲットリンクは不要（インクルードディレクトリで十分）
if(TARGET Eigen3::Eigen)
    target_link_libraries(geometry_lib
        PUBLIC
        Eigen3::Eigen
    )
endif()

if(TARGET igl::core)
    target_link_libraries(geometry_lib
        PUBLIC
        igl::core
    )
endif()

# Pythonバインディングのリンク
target_link_libraries(geometry_module
    PRIVATE
    geometry_lib
    pybind11::module
)

# インクルードディレクトリの設定
target_include_directories(geometry_lib
    PUBLIC
    ${CMAKE_SOURCE_DIR}/src
)

# Eigenのインクルードディレクトリを追加（必須）
if(EIGEN_FOUND AND EIGEN_INCLUDE_DIR)
    target_include_directories(geometry_lib
        PUBLIC
        ${EIGEN_INCLUDE_DIR}
    )
    target_include_directories(geometry_module
        PRIVATE
        ${EIGEN_INCLUDE_DIR}
    )
    message(STATUS "Added Eigen include directory to geometry targets: ${EIGEN_INCLUDE_DIR}")
else()
    message(FATAL_ERROR "EIGEN_INCLUDE_DIR is not set. Eigen is required for geometry module.")
endif()

target_include_directories(geometry_module
    PRIVATE
    ${CMAKE_SOURCE_DIR}/src
)

# ============================================================================
# Phase 3: FDTDソルバー
# ============================================================================

# ============================================================================
# Phase 3: FDTDソルバー（ファイルが存在する場合のみビルド）
# ============================================================================

# FDTDソルバーのソースファイル（存在チェック）
set(FDTD_SOURCES "")
set(FDTD_HEADERS "")

if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/cuda_iwb_solver.cu)
    list(APPEND FDTD_SOURCES src/fdtd/cuda_iwb_solver.cu)
endif()

if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/cuda_boundary_conditions.cu)
    list(APPEND FDTD_SOURCES src/fdtd/cuda_boundary_conditions.cu)
endif()

if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/cuda_source_injection.cu)
    list(APPEND FDTD_SOURCES src/fdtd/cuda_source_injection.cu)
endif()

if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/cuda_listener.cu)
    list(APPEND FDTD_SOURCES src/fdtd/cuda_listener.cu)
endif()

if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/fdtd_solver.h)
    list(APPEND FDTD_HEADERS src/fdtd/fdtd_solver.h)
endif()

# FDTDソルバーライブラリの作成（ソースファイルが存在する場合のみ）
if(FDTD_SOURCES)
    add_library(fdtd_solver STATIC
        ${FDTD_SOURCES}
        ${FDTD_HEADERS}
    )
    
    # CUDAの設定
    set_target_properties(fdtd_solver PROPERTIES
        CUDA_SEPARABLE_COMPILATION ON
        CUDA_RESOLVE_DEVICE_SYMBOLS ON
    )
    
    # リンクライブラリ（ターゲットが存在する場合のみ）
    if(TARGET CUDA::cudart)
        target_link_libraries(fdtd_solver
            CUDA::cudart
        )
    elseif(CUDAToolkit_FOUND)
        target_link_libraries(fdtd_solver
            CUDA::cudart_static
        )
    else()
        # Fallback: 直接ライブラリをリンク
        find_library(CUDART_LIBRARY
            NAMES cudart
            PATHS
            ${CUDAToolkit_LIBRARY_DIR}
            ${CUDA_TOOLKIT_ROOT_DIR}/lib/x64
        )
        if(CUDART_LIBRARY)
            target_link_libraries(fdtd_solver ${CUDART_LIBRARY})
        endif()
    endif()
    
    if(TARGET CUDA::cuda_driver)
        target_link_libraries(fdtd_solver CUDA::cuda_driver)
    endif()
    
    # インストール設定（オプション）
    install(TARGETS fdtd_solver
        LIBRARY DESTINATION lib
        ARCHIVE DESTINATION lib
    )
    
    if(FDTD_HEADERS)
        install(FILES ${FDTD_HEADERS}
            DESTINATION include/fdtd
        )
    endif()
    
    message(STATUS "FDTD solver library will be built")
    
    # Pythonバインディングモジュールの作成
    if(EXISTS ${CMAKE_SOURCE_DIR}/src/fdtd/pybind_fdtd.cpp)
        pybind11_add_module(fdtd_module
            src/fdtd/pybind_fdtd.cpp
        )
        
        # FDTDソルバーライブラリとリンク
        target_link_libraries(fdtd_module
            PRIVATE
            fdtd_solver
            pybind11::module
        )
        
        # インクルードディレクトリの設定
        target_include_directories(fdtd_module
            PRIVATE
            ${CMAKE_SOURCE_DIR}/src
        )
        
        message(STATUS "FDTD Python binding module will be built")
    else()
        message(STATUS "FDTD Python binding source not found, skipping Python module")
    endif()
else()
    message(STATUS "FDTD solver source files not found, skipping FDTD library")
endif()

# ============================================================================
# Phase 4: AudioStreamモジュール（PortAudioが利用可能な場合のみ）
# ============================================================================

if(PORTAUDIO_FOUND AND EXISTS ${CMAKE_SOURCE_DIR}/src/audio/portaudio_stream.cpp)
    # AudioStreamライブラリの作成
    add_library(audio_stream STATIC
        src/audio/portaudio_stream.cpp
        src/audio/portaudio_stream.h
    )
    
    # インクルードディレクトリの設定
    target_include_directories(audio_stream
        PUBLIC
        ${CMAKE_SOURCE_DIR}/src
        ${PORTAUDIO_INCLUDE_DIR}
    )
    
    # CUDAランタイムのインクルードディレクトリを追加
    if(TARGET CUDA::cudart)
        get_target_property(CUDA_INCLUDE_DIRS CUDA::cudart INTERFACE_INCLUDE_DIRECTORIES)
        if(CUDA_INCLUDE_DIRS)
            target_include_directories(audio_stream
                PUBLIC
                ${CUDA_INCLUDE_DIRS}
            )
        endif()
    elseif(CUDAToolkit_FOUND)
        target_include_directories(audio_stream
            PUBLIC
            ${CUDAToolkit_INCLUDE_DIRS}
        )
    endif()
    
    # PortAudioライブラリとリンク
    if(TARGET portaudio)
        # vcpkgのportaudioターゲットを使用する場合
        target_link_libraries(audio_stream
            PUBLIC
            portaudio
        )
        # DLLのパスを取得（複数の方法を試行）
        if(DEFINED PORTAUDIO_DLL_LOCATION AND PORTAUDIO_DLL_LOCATION)
            # 既に設定されている場合は使用
        else()
            get_target_property(PORTAUDIO_DLL_LOCATION portaudio IMPORTED_LOCATION_RELEASE)
            if(NOT PORTAUDIO_DLL_LOCATION)
                get_target_property(PORTAUDIO_DLL_LOCATION portaudio IMPORTED_LOCATION)
            endif()
            # ターゲットプロパティから取得できない場合は、インクルードディレクトリから推測
            if(NOT PORTAUDIO_DLL_LOCATION AND PORTAUDIO_INCLUDE_DIR)
                get_filename_component(PORTAUDIO_BASE_DIR ${PORTAUDIO_INCLUDE_DIR} DIRECTORY)
                set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_BASE_DIR}/bin/portaudio.dll")
                if(NOT EXISTS "${PORTAUDIO_DLL_LOCATION}")
                    # vcpkg_installedの構造に合わせる
                    set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_BASE_DIR}/../bin/portaudio.dll")
                endif()
            endif()
        endif()
    else()
        # 直接ライブラリパスを使用する場合
        target_link_libraries(audio_stream
            PUBLIC
            ${PORTAUDIO_LIBRARY}
        )
        # DLLのパスを推測（ライブラリパスから）
        if(PORTAUDIO_LIBRARY)
            get_filename_component(PORTAUDIO_LIB_DIR ${PORTAUDIO_LIBRARY} DIRECTORY)
            set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_LIB_DIR}/../bin/portaudio.dll")
            if(NOT EXISTS "${PORTAUDIO_DLL_LOCATION}")
                set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_LIB_DIR}/portaudio.dll")
            endif()
        elseif(PORTAUDIO_INCLUDE_DIR)
            # インクルードディレクトリから推測
            get_filename_component(PORTAUDIO_BASE_DIR ${PORTAUDIO_INCLUDE_DIR} DIRECTORY)
            set(PORTAUDIO_DLL_LOCATION "${PORTAUDIO_BASE_DIR}/bin/portaudio.dll")
        endif()
    endif()
    
    # CUDAランタイムライブラリとリンク（リスナー位置での圧力値取得用）
    if(TARGET CUDA::cudart)
        target_link_libraries(audio_stream
            PUBLIC
            CUDA::cudart
        )
    elseif(CUDAToolkit_FOUND)
        target_link_libraries(audio_stream
            PUBLIC
            CUDA::cudart_static
        )
    endif()
    
    message(STATUS "AudioStream library will be built")
    
    # Pythonバインディングモジュールの作成
    if(EXISTS ${CMAKE_SOURCE_DIR}/src/audio/pybind_audio.cpp)
        pybind11_add_module(audio_module
            src/audio/pybind_audio.cpp
        )
        
        # AudioStreamライブラリとリンク
        target_link_libraries(audio_module
            PRIVATE
            audio_stream
            pybind11::module
        )
        
        # PortAudioライブラリもリンク（audio_stream経由で伝播するが、明示的に追加）
        if(TARGET portaudio)
            target_link_libraries(audio_module
                PRIVATE
                portaudio
            )
        else()
            target_link_libraries(audio_module
                PRIVATE
                ${PORTAUDIO_LIBRARY}
            )
        endif()
        
        # インクルードディレクトリの設定
        target_include_directories(audio_module
            PRIVATE
            ${CMAKE_SOURCE_DIR}/src
            ${PORTAUDIO_INCLUDE_DIR}
        )
        
        # Windowsの場合、portaudio.dllをビルド出力ディレクトリにコピー
        if(WIN32 AND PORTAUDIO_DLL_LOCATION AND EXISTS "${PORTAUDIO_DLL_LOCATION}")
            # Release構成用
            add_custom_command(TARGET audio_module POST_BUILD
                COMMAND ${CMAKE_COMMAND} -E copy_if_different
                "${PORTAUDIO_DLL_LOCATION}"
                $<TARGET_FILE_DIR:audio_module>
                COMMENT "Copying portaudio.dll to output directory"
            )
            message(STATUS "PortAudio DLL will be copied to output directory: ${PORTAUDIO_DLL_LOCATION}")
        endif()
        
        message(STATUS "Audio Python binding module will be built")
    else()
        message(STATUS "Audio Python binding source not found, skipping audio_module")
    endif()
else()
    if(NOT PORTAUDIO_FOUND)
        message(STATUS "PortAudio not found, skipping AudioStream library")
    else()
        message(STATUS "AudioStream source files not found, skipping AudioStream library")
    endif()
endif()

