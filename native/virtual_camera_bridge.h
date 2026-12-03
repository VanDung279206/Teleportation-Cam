#pragma once

#include <windows.h>
#include <mfapi.h>
#include <mfidl.h>
#include <cwctype>
#include <string>

namespace teleport {
inline constexpr wchar_t sourceId[] = L"{C0F2C86A-F627-46FA-AC07-232557069F69}";
inline constexpr wchar_t cameraName[] = L"Teleportation Cam";
inline constexpr DWORD width = 1280;
inline constexpr DWORD height = 720;
inline constexpr DWORD fps = 30;
inline constexpr DWORD lumaBytes = width * height;
inline constexpr DWORD frameBytes = lumaBytes * 3 / 2;

inline std::wstring pipeName(IMFAttributes* attributes) {
    wchar_t* link = nullptr;
    UINT32 length = 0;
    if (FAILED(attributes->GetAllocatedString(
            MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_SYMBOLIC_LINK, &link, &length))) {
        return {};
    }
    // The registration and source see the same case-insensitive device link.
    ULONGLONG hash = 14695981039346656037ULL;
    for (UINT32 i = 0; i < length; ++i) {
        hash ^= static_cast<ULONGLONG>(std::towlower(link[i]));
        hash *= 1099511628211ULL;
    }
    CoTaskMemFree(link);
    return L"\\\\.\\pipe\\TeleportationCam.Frame.v1." + std::to_wstring(hash);
}

class Handle {
public:
    explicit Handle(HANDLE value = nullptr) : value_(value) {}
    ~Handle() { if (*this) CloseHandle(value_); }
    Handle(const Handle&) = delete;
    Handle& operator=(const Handle&) = delete;
    explicit operator bool() const { return value_ && value_ != INVALID_HANDLE_VALUE; }
    operator HANDLE() const { return value_; }

private:
    HANDLE value_;
};
}
