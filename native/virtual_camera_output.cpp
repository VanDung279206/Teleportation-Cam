#include "virtual_camera_bridge.h"
#include <mfvirtualcamera.h>
#include <sddl.h>
#include <wrl.h>
#include <atomic>
#include <future>
#include <memory>
#include <mutex>
#include <new>
#include <thread>
#include <vector>

using Microsoft::WRL::ComPtr;
using Microsoft::WRL::Make;
using Microsoft::WRL::RuntimeClass;
using Microsoft::WRL::RuntimeClassFlags;
using Microsoft::WRL::ClassicCom;
using namespace teleport;

namespace {
using CreateVirtualCamera = decltype(&MFCreateVirtualCamera);

class DemandCallback final : public RuntimeClass<RuntimeClassFlags<ClassicCom>, IMFAsyncCallback,
                                                  Microsoft::WRL::FtmBase> {
public:
    std::atomic<HRESULT> error{S_OK};

    STDMETHODIMP GetParameters(DWORD*, DWORD*) override { return E_NOTIMPL; }

    STDMETHODIMP Invoke(IMFAsyncResult* result) override {
        ComPtr<IUnknown> object;
        ComPtr<IMFMediaEvent> event;
        if (FAILED(result->GetObject(&object)) || FAILED(object.As(&event))) return S_OK;
        MediaEventType type;
        HRESULT status;
        if (SUCCEEDED(event->GetType(&type)) && type == MEError &&
            SUCCEEDED(event->GetStatus(&status)) && FAILED(status)) error = status;
        return S_OK;
    }
};

HRESULT makePipeSecurity(PSECURITY_DESCRIPTOR* descriptor) {
    HANDLE tokenValue;
    if (!OpenProcessToken(GetCurrentProcess(), TOKEN_QUERY, &tokenValue))
        return HRESULT_FROM_WIN32(GetLastError());
    Handle token(tokenValue);
    DWORD length = 0;
    GetTokenInformation(token, TokenUser, nullptr, 0, &length);
    std::vector<BYTE> buffer(length);
    if (!GetTokenInformation(token, TokenUser, buffer.data(), length, &length))
        return HRESULT_FROM_WIN32(GetLastError());
    wchar_t* sid = nullptr;
    if (!ConvertSidToStringSidW(reinterpret_cast<TOKEN_USER*>(buffer.data())->User.Sid, &sid))
        return HRESULT_FROM_WIN32(GetLastError());
    // Grant read and acknowledgement rights to NT SERVICE\FrameServer,
    // without granting FILE_CREATE_PIPE_INSTANCE or access to other services.
    std::wstring sddl = L"D:P(A;;0x12008b;;;S-1-5-80-3915894004-2104103821-3047269622-1811662266-774708259)(A;;GA;;;";
    sddl += sid;
    LocalFree(sid);
    sddl += L")";
    if (!ConvertStringSecurityDescriptorToSecurityDescriptorW(
            sddl.c_str(), SDDL_REVISION_1, descriptor, nullptr))
        return HRESULT_FROM_WIN32(GetLastError());
    return S_OK;
}

class CameraOutput {
public:
    ~CameraOutput() {
        if (stop_) SetEvent(stop_);
        if (registration_.joinable()) registration_.join();
        if (worker_.joinable()) worker_.join();
    }

    HRESULT open() {
        if (!stop_) return E_OUTOFMEMORY;
        std::promise<HRESULT> completed;
        auto result = completed.get_future();
        registration_ = std::thread([this, completed = std::move(completed)]() mutable {
            HRESULT status;
            try {
                status = registerCamera();
            } catch (const std::bad_alloc&) {
                status = E_OUTOFMEMORY;
            } catch (...) {
                status = E_FAIL;
            }
            completed.set_value(status);
            if (SUCCEEDED(status)) WaitForSingleObject(stop_, INFINITE);
            shutdownRegistration();
        });
        return result.get();
    }

private:
    void shutdownRegistration() {
        if (camera_) {
            camera_->Stop();
            camera_->Shutdown();
            camera_.Reset();
        }
        if (mfStarted_) MFShutdown();
        if (library_) FreeLibrary(library_);
        if (comStarted_) CoUninitialize();
    }

    HRESULT registerCamera() {
        HRESULT hr = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        if (FAILED(hr)) return hr;
        comStarted_ = true;
        hr = MFStartup(MF_VERSION);
        if (FAILED(hr)) return hr;
        mfStarted_ = true;
        library_ = LoadLibraryExW(L"mfsensorgroup.dll", nullptr, LOAD_LIBRARY_SEARCH_SYSTEM32);
        if (!library_) return HRESULT_FROM_WIN32(ERROR_NOT_SUPPORTED);
        auto create = reinterpret_cast<CreateVirtualCamera>(
            GetProcAddress(library_, "MFCreateVirtualCamera"));
        if (!create) return HRESULT_FROM_WIN32(ERROR_NOT_SUPPORTED);
        // Machine-wide registration contains only the protected COM DLL.
        // The visible camera device itself belongs to the current user.
        DWORD installed = 0;
        if (RegGetValueW(HKEY_LOCAL_MACHINE,
                         (std::wstring(L"Software\\Classes\\CLSID\\") + sourceId + L"\\InprocServer32").c_str(),
                         L"ThreadingModel", RRF_RT_REG_SZ, nullptr, nullptr, &installed) != ERROR_SUCCESS)
            return HRESULT_FROM_WIN32(ERROR_FILE_NOT_FOUND);
        if (FAILED(hr = create(MFVirtualCameraType_SoftwareCameraSource, MFVirtualCameraLifetime_Session,
                               MFVirtualCameraAccess_CurrentUser, cameraName, sourceId,
                               nullptr, 0, &camera_))) return hr;
        callback = Make<DemandCallback>();
        if (!callback) return E_OUTOFMEMORY;
        if (FAILED(hr = camera_->Start(callback.Get()))) return hr;
        auto name = pipeName(camera_.Get());
        if (name.empty() || !stop_) return E_FAIL;
        return startPipe(name);
    }

public:
    HRESULT startPipe(const std::wstring& name) {
        if (!stop_) return E_OUTOFMEMORY;
        PSECURITY_DESCRIPTOR descriptor;
        HRESULT hr = makePipeSecurity(&descriptor);
        if (FAILED(hr)) return hr;
        SECURITY_ATTRIBUTES security{sizeof(security), descriptor, FALSE};
        HANDLE pipe = CreateNamedPipeW(
            name.c_str(), PIPE_ACCESS_DUPLEX | FILE_FLAG_OVERLAPPED | FILE_FLAG_FIRST_PIPE_INSTANCE,
            PIPE_TYPE_MESSAGE | PIPE_READMODE_MESSAGE | PIPE_WAIT | PIPE_REJECT_REMOTE_CLIENTS,
            1, frameBytes, 0, 0, &security);
        const DWORD error = GetLastError();
        LocalFree(descriptor);
        if (pipe == INVALID_HANDLE_VALUE) return HRESULT_FROM_WIN32(error);
        try {
            worker_ = std::thread([this, pipe] { serve(Handle(pipe)); });
        } catch (...) {
            CloseHandle(pipe);
            throw;
        }
        return S_OK;
    }

    void publish(const BYTE* data) {
        std::lock_guard lock(mutex_);
        updated_ = data ? GetTickCount64() : 0;
        if (data) memcpy(frame_.data(), data, frameBytes);
    }

    bool demanded() const {
        const auto last = lastRead_.load();
        return last && GetTickCount64() - last <= 1500;
    }

    ComPtr<DemandCallback> callback;

private:
    bool wait(HANDLE pipe, OVERLAPPED& operation) {
        HANDLE signals[] = {stop_, operation.hEvent};
        DWORD transferred = 0;
        if (WaitForMultipleObjects(2, signals, FALSE, 200) == WAIT_OBJECT_0 + 1)
            return GetOverlappedResult(pipe, &operation, &transferred, FALSE);
        CancelIoEx(pipe, &operation);
        GetOverlappedResult(pipe, &operation, &transferred, TRUE);
        return false;
    }

    void serve(Handle pipe) {
        Handle event(CreateEventW(nullptr, TRUE, FALSE, nullptr));
        if (!event) return;
        while (WaitForSingleObject(stop_, 0) == WAIT_TIMEOUT) {
            OVERLAPPED connect{};
            connect.hEvent = event;
            ResetEvent(event);
            if (!ConnectNamedPipe(pipe, &connect)) {
                DWORD error = GetLastError();
                if (error != ERROR_PIPE_CONNECTED &&
                    (error != ERROR_IO_PENDING || !wait(pipe, connect))) continue;
            }
            {
                std::lock_guard lock(mutex_);
                if (updated_ && GetTickCount64() - updated_ <= 750) {
                    memcpy(snapshot_.data(), frame_.data(), frameBytes);
                } else {
                    memset(snapshot_.data(), 16, lumaBytes);
                    memset(snapshot_.data() + lumaBytes, 128, frameBytes - lumaBytes);
                }
            }
            OVERLAPPED write{};
            write.hEvent = event;
            ResetEvent(event);
            if (!WriteFile(pipe, snapshot_.data(), frameBytes, nullptr, &write) &&
                GetLastError() == ERROR_IO_PENDING) wait(pipe, write);
            // An acknowledgement ensures bytes were consumed before disconnect.
            OVERLAPPED acknowledge{};
            acknowledge.hEvent = event;
            BYTE consumed = 0;
            ResetEvent(event);
            bool acknowledged = ReadFile(pipe, &consumed, 1, nullptr, &acknowledge) != FALSE;
            if (!acknowledged && GetLastError() == ERROR_IO_PENDING) acknowledged = wait(pipe, acknowledge);
            if (acknowledged && consumed == 1) lastRead_ = GetTickCount64();
            DisconnectNamedPipe(pipe);
        }
    }

    Handle stop_{CreateEventW(nullptr, TRUE, FALSE, nullptr)};
    bool mfStarted_ = false;
    bool comStarted_ = false;
    HMODULE library_ = nullptr;
    ComPtr<IMFVirtualCamera> camera_;
    std::mutex mutex_;
    std::vector<BYTE> frame_ = std::vector<BYTE>(frameBytes);
    std::vector<BYTE> snapshot_ = std::vector<BYTE>(frameBytes);
    ULONGLONG updated_ = 0;
    std::atomic<ULONGLONG> lastRead_{0};
    std::thread worker_;
    std::thread registration_;
};

HRESULT startOutput(CameraOutput** output, const wchar_t* testLink) noexcept {
    if (!output) return E_POINTER;
    *output = nullptr;
    try {
        auto instance = std::make_unique<CameraOutput>();
        HRESULT hr;
        if (testLink) {
            ComPtr<IMFAttributes> attrs;
            if (FAILED(hr = MFCreateAttributes(&attrs, 1))) return hr;
            if (FAILED(hr = attrs->SetString(MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_SYMBOLIC_LINK,
                                             testLink))) return hr;
            hr = instance->startPipe(pipeName(attrs.Get()));
        } else {
            hr = instance->open();
        }
        if (SUCCEEDED(hr)) *output = instance.release();
        return hr;
    } catch (const std::bad_alloc&) {
        return E_OUTOFMEMORY;
    } catch (...) {
        return E_FAIL;
    }
}
}

extern "C" __declspec(dllexport) HRESULT tc_open(CameraOutput** output) {
    return startOutput(output, nullptr);
}
extern "C" __declspec(dllexport) HRESULT tc_demand(CameraOutput* output) {
    HRESULT hr = output->callback ? output->callback->error.exchange(S_OK) : S_OK;
    return FAILED(hr) ? hr : output->demanded() ? S_OK : S_FALSE;
}
extern "C" __declspec(dllexport) void tc_publish(CameraOutput* output, const BYTE* frame) {
    output->publish(frame);
}
extern "C" __declspec(dllexport) void tc_close(CameraOutput* output) {
    delete output;
}
#ifdef TELEPORT_TEST_TRANSPORT
extern "C" __declspec(dllexport) HRESULT tc_open_test(CameraOutput** output, const wchar_t* link) {
    return startOutput(output, link);
}
#endif
