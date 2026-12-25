cmake_minimum_required(VERSION 3.25)
project(HavokLiveEditor LANGUAGES CXX)
set(HLE_COMMONLIB_SOURCE "" CACHE PATH "Optional CommonLibSSE-NG checkout with submodules")
if(HLE_COMMONLIB_SOURCE)
    set(BUILD_TESTS OFF CACHE BOOL "Build CommonLibSSE tests")
    set(COMMONLIB_ENABLE_IPO OFF CACHE BOOL "Build CommonLibSSE with IPO")
    add_subdirectory("${HLE_COMMONLIB_SOURCE}" commonlib EXCLUDE_FROM_ALL)
else()
    find_package(CommonLibSSE CONFIG REQUIRED)
endif()
include(FetchContent)
FetchContent_Declare(imgui
    URL https://codeload.github.com/ocornut/imgui/tar.gz/refs/tags/v1.92.5-docking
    URL_HASH SHA256=c816c20e8c75f3e15ae867350e79925502d1a6a85938bb1a73b8927e5f31f9cb)
FetchContent_MakeAvailable(imgui)
add_library(hle_imgui STATIC
    ${imgui_SOURCE_DIR}/imgui.cpp ${imgui_SOURCE_DIR}/imgui_draw.cpp
    ${imgui_SOURCE_DIR}/imgui_widgets.cpp ${imgui_SOURCE_DIR}/imgui_tables.cpp
    ${imgui_SOURCE_DIR}/backends/imgui_impl_dx11.cpp)
target_include_directories(hle_imgui PUBLIC ${imgui_SOURCE_DIR})
target_compile_features(hle_imgui PRIVATE cxx_std_23)
target_link_libraries(hle_imgui PRIVATE d3d11 d3dcompiler)
add_library(HavokLiveEditor SHARED plugin.cpp motion.cpp contact.cpp inspector.cpp actors.cpp movement.cpp projects.cpp
    animation.cpp animation_ui.cpp trajectory.cpp sets.cpp sets_ui.cpp reload.cpp graph.cpp idle.cpp desktop.cpp)
set(HLE_EDITOR "" CACHE PATH "NativeAOT static editor publish directory")
if(HLE_EDITOR)
    target_compile_definitions(HavokLiveEditor PRIVATE HLE_IN_PROCESS)
    add_library(hle_editor_runtime INTERFACE)
    target_link_directories(hle_editor_runtime INTERFACE "${HLE_EDITOR}/sdk")
    target_link_libraries(hle_editor_runtime INTERFACE "${HLE_EDITOR}/Editor.lib"
        "${HLE_EDITOR}/sdk/bootstrapperdll.obj" Runtime.WorkstationGC Runtime.VxsortDisabled
        eventpipe-disabled standalonegc-disabled zlibstatic System.Globalization.Native.Aot
        System.IO.Compression.Native.Aot advapi32 bcrypt crypt32 iphlpapi mswsock ncrypt
        normaliz ntdll ole32 oleaut32 secur32 user32 version ws2_32)
    target_link_options(hle_editor_runtime INTERFACE /NODEFAULTLIB:libucrt.lib /DEFAULTLIB:ucrt.lib /IGNORE:4104)
    target_link_libraries(HavokLiveEditor PRIVATE hle_editor_runtime)
    add_executable(hle_check EXCLUDE_FROM_ALL ../editor/check.cpp)
    target_compile_features(hle_check PRIVATE cxx_std_23)
    target_link_libraries(hle_check PRIVATE hle_editor_runtime)
    install(DIRECTORY "${HLE_EDITOR}/licenses/" DESTINATION licenses/Editor COMPONENT plugin)
endif()
target_compile_features(HavokLiveEditor PRIVATE cxx_std_23)
target_compile_options(HavokLiveEditor PRIVATE /utf-8 /bigobj)
target_link_options(HavokLiveEditor PRIVATE /INCREMENTAL:NO)
target_link_libraries(HavokLiveEditor PRIVATE CommonLibSSE::CommonLibSSE hle_imgui)
install(TARGETS HavokLiveEditor RUNTIME DESTINATION SKSE/Plugins COMPONENT plugin)
install(FILES "${imgui_SOURCE_DIR}/LICENSE.txt" DESTINATION licenses RENAME Dear-ImGui.txt COMPONENT plugin)
if(HLE_COMMONLIB_SOURCE)
    install(FILES "${HLE_COMMONLIB_SOURCE}/COPYING.txt" "${HLE_COMMONLIB_SOURCE}/EXCEPTIONS.md"
            DESTINATION licenses/CommonLibSSE-NG COMPONENT plugin)
endif()
