#include "../native/virtual_camera_bridge.h"
#include <mfreadwrite.h>
#include <wrl.h>
#include <cstdio>
#include <memory>
#include <stdexcept>
#include <vector>

using Microsoft::WRL::ComPtr;
using namespace teleport;

namespace {
void require(HRESULT status, const char* operation) {
    if (FAILED(status)) {
        std::fprintf(stderr, "%s: 0x%08lX\n", operation, static_cast<unsigned long>(status));
        throw std::runtime_error(operation);
    }
}

template <typename F>
F address(HMODULE library, const char* name) {
    auto function = GetProcAddress(library, name);
    if (!function) throw std::runtime_error(name);
    return reinterpret_cast<F>(function);
}

ComPtr<IMFMediaSource> localSource(const wchar_t* link) {
    auto library = LoadLibraryW(L"virtual_camera_source.dll");
    auto factory = address<decltype(&DllGetClassObject)>(library, "DllGetClassObject");
    CLSID clsid;
    require(CLSIDFromString(sourceId, &clsid), "Parse CLSID");
    ComPtr<IClassFactory> creator;
    require(factory(clsid, IID_PPV_ARGS(&creator)), "Find COM class");
    ComPtr<IMFActivate> activate;
    require(creator->CreateInstance(nullptr, IID_PPV_ARGS(&activate)), "Create activation");
    require(activate->SetString(MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_SYMBOLIC_LINK, link), "Set link");
    ComPtr<IMFMediaSource> source;
    require(activate->ActivateObject(IID_PPV_ARGS(&source)), "Activate source");
    return source;
}

ComPtr<IMFMediaSource> registeredSource() {
    ComPtr<IMFAttributes> search;
    require(MFCreateAttributes(&search, 1), "Create search");
    require(search->SetGUID(MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE,
                            MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID), "Set camera type");
    IMFActivate** devices = nullptr;
    UINT32 count = 0;
    require(MFEnumDeviceSources(search.Get(), &devices, &count), "Enumerate cameras");
    ComPtr<IMFActivate> match;
    for (UINT32 i = 0; i < count; ++i) {
        wchar_t* name = nullptr;
        UINT32 length = 0;
        devices[i]->GetAllocatedString(MF_DEVSOURCE_ATTRIBUTE_FRIENDLY_NAME, &name, &length);
        if (name && wcsncmp(name, cameraName, std::size(cameraName) - 1) == 0) match = devices[i];
        CoTaskMemFree(name);
        devices[i]->Release();
    }
    CoTaskMemFree(devices);
    if (!match) throw std::runtime_error("Teleportation Cam missing from Windows camera enumeration");
    ComPtr<IMFMediaSource> source;
    require(match->ActivateObject(IID_PPV_ARGS(&source)), "Activate OS virtual camera");
    return source;
}

LONGLONG readFrame(IMFSourceReader* reader, BYTE y, BYTE u, BYTE v) {
    for (int attempt = 0; attempt < 50; ++attempt) {
        DWORD flags = 0;
        LONGLONG timestamp = 0;
        ComPtr<IMFSample> sample;
        require(reader->ReadSample(MF_SOURCE_READER_FIRST_VIDEO_STREAM, 0, nullptr, &flags,
                                    &timestamp, &sample), "Read camera sample");
        if (flags & MF_SOURCE_READERF_ERROR) throw std::runtime_error("Stream error");
        if (!sample) continue;
        ComPtr<IMFMediaBuffer> buffer;
        require(sample->ConvertToContiguousBuffer(&buffer), "Get sample buffer");
        BYTE* bytes = nullptr;
        DWORD length = 0;
        require(buffer->Lock(&bytes, nullptr, &length), "Lock sample bytes");
        const bool matches = length == frameBytes && bytes[0] == y &&
                             bytes[lumaBytes] == u && bytes[lumaBytes + 1] == v;
        if (!matches && attempt == 0) {
            std::fprintf(stderr, "Expected NV12 %u/%u/%u; got %lu bytes %u/%u/%u\n",
                y, u, v, length, length ? bytes[0] : 0, length > lumaBytes ? bytes[lumaBytes] : 0,
                length > lumaBytes + 1 ? bytes[lumaBytes + 1] : 0);
        }
        buffer->Unlock();
        if (matches) return timestamp;
    }
    throw std::runtime_error("Camera pixels did not match published synthetic NV12");
}

int check(bool registered) {
    const auto link = L"Teleportation-Cam-probe-" + std::to_wstring(GetCurrentProcessId());
    HMODULE output = LoadLibraryW(registered ? L"virtual_camera_output.dll" : L"virtual_camera_test.dll");
    using Open = HRESULT(*)(void**);
    using OpenTest = HRESULT(*)(void**, const wchar_t*);
    auto demand = address<HRESULT(*)(void*)>(output, "tc_demand");
    auto publish = address<void(*)(void*, const BYTE*)>(output, "tc_publish");
    auto close = address<void(*)(void*)>(output, "tc_close");
    void* handle = nullptr;
    require(registered ? address<Open>(output, "tc_open")(&handle)
                       : address<OpenTest>(output, "tc_open_test")(&handle, link.c_str()),
            "Open camera publisher");
    std::unique_ptr<void, decltype(close)> camera(handle, close);
    if (demand(handle) != S_FALSE) throw std::runtime_error("Opening publisher generated demand");
    auto source = registered ? registeredSource() : localSource(link.c_str());
    ComPtr<IMFSourceReader> reader;
    require(MFCreateSourceReaderFromMediaSource(source.Get(), nullptr, &reader), "Create reader");
    ComPtr<IMFMediaType> type;
    require(reader->GetCurrentMediaType(MF_SOURCE_READER_FIRST_VIDEO_STREAM, &type), "Get media type");
    GUID format;
    require(type->GetGUID(MF_MT_SUBTYPE, &format), "Get pixel format");
    if (format != MFVideoFormat_NV12) throw std::runtime_error("Expected native NV12");
    readFrame(reader.Get(), 16, 128, 128);
    std::vector<BYTE> pixels(frameBytes, 89);
    pixels[lumaBytes] = 199;
    pixels[lumaBytes + 1] = 53;
    publish(handle, pixels.data());
    const auto first = readFrame(reader.Get(), 89, 199, 53);
    if (demand(handle) != S_OK) throw std::runtime_error("Reading a sample did not signal demand");
    const auto second = readFrame(reader.Get(), 89, 199, 53);
    if (second <= first) throw std::runtime_error("Sample timestamps did not advance");
    publish(handle, nullptr);
    readFrame(reader.Get(), 16, 128, 128);
    publish(handle, pixels.data());
    readFrame(reader.Get(), 89, 199, 53);
    Sleep(850);
    readFrame(reader.Get(), 16, 128, 128);
    reader.Reset();
    source->Shutdown();
    Sleep(1650);
    if (demand(handle) != S_FALSE) throw std::runtime_error("Demand did not clear after capture stopped");
    std::printf("%s: NV12 720p, timestamps, demand, clearing and stale frame timeout passed.\n",
                registered ? "Windows Camera Frame Server" : "In-process Media Foundation reader");
    return 0;
}
}

int wmain(int argc, wchar_t** argv) {
    int status = 1;
    require(CoInitializeEx(nullptr, COINIT_MULTITHREADED), "Initialize COM");
    require(MFStartup(MF_VERSION), "Start Media Foundation");
    try {
        status = check(argc == 2 && wcscmp(argv[1], L"--registered") == 0);
    } catch (const std::exception& error) {
        std::fprintf(stderr, "Camera probe failed: %s\n", error.what());
    }
    MFShutdown();
    CoUninitialize();
    return status;
}
