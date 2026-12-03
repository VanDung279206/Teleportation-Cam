#include "virtual_camera_bridge.h"
#include <mferror.h>
#include <ks.h>
#include <ksmedia.h>
#include <ksproxy.h>
#include <wrl.h>
#include <atomic>
#include <chrono>
#include <condition_variable>
#include <deque>
#include <mutex>
#include <thread>

using namespace Microsoft::WRL;
using namespace teleport;

#define RETURN_IF_FAILED(expression) do { HRESULT status_ = (expression); if (FAILED(status_)) return status_; } while (false)

namespace {
std::atomic<long> objects{0};
class ObjectLifetime {
public:
    ObjectLifetime() { ++objects; }
    ~ObjectLifetime() { --objects; }
};

bool transfer(HANDLE pipe, void* data, DWORD length, bool writing) {
    Handle event(CreateEventW(nullptr, TRUE, FALSE, nullptr));
    if (!event) return false;
    OVERLAPPED operation{};
    operation.hEvent = event;
    DWORD bytes = 0;
    BOOL completed = writing ? WriteFile(pipe, data, length, &bytes, &operation)
                             : ReadFile(pipe, data, length, &bytes, &operation);
    if (completed) return bytes == length;
    if (GetLastError() != ERROR_IO_PENDING) return false;
    if (WaitForSingleObject(event, 50) != WAIT_OBJECT_0) {
        CancelIoEx(pipe, &operation);
        GetOverlappedResult(pipe, &operation, &bytes, TRUE);
        return false;
    }
    return GetOverlappedResult(pipe, &operation, &bytes, FALSE) && bytes == length;
}

void readFrame(const std::wstring& name, BYTE* bytes) {
    if (!name.empty()) {
        Handle pipe(CreateFileW(name.c_str(), GENERIC_READ | FILE_WRITE_DATA, 0, nullptr, OPEN_EXISTING,
                                FILE_FLAG_OVERLAPPED | SECURITY_SQOS_PRESENT | SECURITY_IDENTIFICATION,
                                nullptr));
        if (pipe && transfer(pipe, bytes, frameBytes, false)) {
            BYTE received = 1;
            transfer(pipe, &received, 1, true);
            return;
        }
    }
    memset(bytes, 16, lumaBytes);
    memset(bytes + lumaBytes, 128, frameBytes - lumaBytes);
}

// Event queues are immutable after initialization. Their own Shutdown wakes
// blocked consumers; never hold a stream/source lock while getting an event.
#define EVENT_QUEUE_METHODS \
    STDMETHODIMP GetEvent(DWORD flags, IMFMediaEvent** event) override { return events_->GetEvent(flags, event); } \
    STDMETHODIMP BeginGetEvent(IMFAsyncCallback* cb, IUnknown* state) override { return events_->BeginGetEvent(cb, state); } \
    STDMETHODIMP EndGetEvent(IMFAsyncResult* result, IMFMediaEvent** event) override { return events_->EndGetEvent(result, event); } \
    STDMETHODIMP QueueEvent(MediaEventType type, REFGUID ext, HRESULT status, const PROPVARIANT* outValue) override { \
        return events_->QueueEventParamVar(type, ext, status, outValue); \
    }

class Stream final : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
    ChainInterfaces<IMFMediaStream2, IMFMediaStream, IMFMediaEventGenerator>, FtmBase> {
public:
    HRESULT initialize() {
        RETURN_IF_FAILED(MFCreateEventQueue(&events_));
        ComPtr<IMFMediaType> type;
        RETURN_IF_FAILED(MFCreateMediaType(&type));
        RETURN_IF_FAILED(type->SetGUID(MF_MT_MAJOR_TYPE, MFMediaType_Video));
        RETURN_IF_FAILED(type->SetGUID(MF_MT_SUBTYPE, MFVideoFormat_NV12));
        RETURN_IF_FAILED(MFSetAttributeSize(type.Get(), MF_MT_FRAME_SIZE, width, height));
        RETURN_IF_FAILED(MFSetAttributeRatio(type.Get(), MF_MT_FRAME_RATE, fps, 1));
        RETURN_IF_FAILED(MFSetAttributeRatio(type.Get(), MF_MT_PIXEL_ASPECT_RATIO, 1, 1));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_INTERLACE_MODE, MFVideoInterlace_Progressive));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_YUV_MATRIX, MFVideoTransferMatrix_BT601));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_VIDEO_NOMINAL_RANGE, MFNominalRange_16_235));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_DEFAULT_STRIDE, width));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_SAMPLE_SIZE, frameBytes));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_FIXED_SIZE_SAMPLES, TRUE));
        RETURN_IF_FAILED(type->SetUINT32(MF_MT_ALL_SAMPLES_INDEPENDENT, TRUE));
        IMFMediaType* types[] = {type.Get()};
        RETURN_IF_FAILED(MFCreateStreamDescriptor(0, 1, types, &descriptor_));
        ComPtr<IMFMediaTypeHandler> handler;
        RETURN_IF_FAILED(descriptor_->GetMediaTypeHandler(&handler));
        RETURN_IF_FAILED(handler->SetCurrentMediaType(type.Get()));
        RETURN_IF_FAILED(descriptor_->SetGUID(MF_DEVICESTREAM_STREAM_CATEGORY, PINNAME_VIDEO_CAPTURE));
        RETURN_IF_FAILED(descriptor_->SetUINT32(MF_DEVICESTREAM_STREAM_ID, 0));
        RETURN_IF_FAILED(descriptor_->SetUINT32(MF_DEVICESTREAM_ATTRIBUTE_FRAMESOURCE_TYPES, 1));
        RETURN_IF_FAILED(descriptor_->SetUINT32(MF_DEVICESTREAM_FRAMESERVER_SHARED, 1));
        return S_OK;
    }

    void attach(IMFMediaSource* parent) { parent_ = parent; }

    HRESULT start(IMFAttributes* attributes) {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        try {
            name_ = pipeName(attributes);
            if (!worker_.joinable()) worker_ = std::thread([this] { run(); });
        } catch (...) {
            return E_OUTOFMEMORY;
        }
        setState(MF_STREAM_STATE_RUNNING);
        return events_->QueueEventParamVar(MEStreamStarted, GUID_NULL, S_OK, nullptr);
    }

    HRESULT stop() {
        std::lock_guard lock(mutex_);
        setState(MF_STREAM_STATE_STOPPED);
        return events_->QueueEventParamVar(MEStreamStopped, GUID_NULL, S_OK, nullptr);
    }

    void shutdown() {
        {
            std::lock_guard lock(mutex_);
            closed_ = true;
            setState(MF_STREAM_STATE_STOPPED);
            parent_.Reset();
        }
        if (worker_.joinable()) worker_.join();
        events_->Shutdown();
    }

    EVENT_QUEUE_METHODS

    STDMETHODIMP GetMediaSource(IMFMediaSource** outValue) override {
        std::lock_guard lock(mutex_);
        return closed_ ? MF_E_SHUTDOWN : parent_.CopyTo(outValue);
    }

    STDMETHODIMP GetStreamDescriptor(IMFStreamDescriptor** outValue) override {
        std::lock_guard lock(mutex_);
        return closed_ ? MF_E_SHUTDOWN : descriptor_.CopyTo(outValue);
    }

    STDMETHODIMP RequestSample(IUnknown* token) override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        if (state_ != MF_STREAM_STATE_RUNNING) return MF_E_INVALIDREQUEST;
        if (requests_.size() >= 8) return MF_E_NOTACCEPTING;
        try {
            requests_.emplace_back(token);
        } catch (...) {
            return E_OUTOFMEMORY;
        }
        ready_.notify_one();
        return S_OK;
    }

    STDMETHODIMP SetStreamState(MF_STREAM_STATE state) override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        if (state != MF_STREAM_STATE_RUNNING && state != MF_STREAM_STATE_PAUSED &&
            state != MF_STREAM_STATE_STOPPED) return E_INVALIDARG;
        if (state_ == MF_STREAM_STATE_STOPPED && state != MF_STREAM_STATE_STOPPED)
            return MF_E_INVALID_STATE_TRANSITION;
        if (state != state_) setState(state);
        return S_OK;
    }

    STDMETHODIMP GetStreamState(MF_STREAM_STATE* state) override {
        if (!state) return E_POINTER;
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        *state = state_;
        return S_OK;
    }

private:
    void setState(MF_STREAM_STATE state) {
        state_ = state;
        ++generation_;
        requests_.clear();
        ready_.notify_all();
    }

    HRESULT sample(const std::wstring& name, IUnknown* token, IMFSample** outValue) {
        ComPtr<IMFMediaBuffer> buffer;
        RETURN_IF_FAILED(MFCreateMemoryBuffer(frameBytes, &buffer));
        BYTE* bytes = nullptr;
        RETURN_IF_FAILED(buffer->Lock(&bytes, nullptr, nullptr));
        readFrame(name, bytes);
        RETURN_IF_FAILED(buffer->Unlock());
        RETURN_IF_FAILED(buffer->SetCurrentLength(frameBytes));
        ComPtr<IMFSample> frame;
        RETURN_IF_FAILED(MFCreateSample(&frame));
        RETURN_IF_FAILED(frame->AddBuffer(buffer.Get()));
        RETURN_IF_FAILED(frame->SetSampleTime(MFGetSystemTime()));
        RETURN_IF_FAILED(frame->SetSampleDuration(10'000'000 / fps));
        if (token) RETURN_IF_FAILED(frame->SetUnknown(MFSampleExtension_Token, token));
        return frame.CopyTo(outValue);
    }

    void run() noexcept {
        const HRESULT com = CoInitializeEx(nullptr, COINIT_MULTITHREADED);
        try {
            using Clock = std::chrono::steady_clock;
            auto next = Clock::now();
            std::unique_lock lock(mutex_);
            while (!closed_) {
                ready_.wait(lock, [this] { return closed_ || !requests_.empty(); });
                if (closed_) break;
                const auto generation = generation_;
                if (ready_.wait_until(lock, next, [this, generation] { return generation != generation_; }))
                    continue;
                auto token = std::move(requests_.front());
                requests_.pop_front();
                auto name = name_;
                next = Clock::now() + std::chrono::nanoseconds(1'000'000'000 / fps);
                lock.unlock();
                ComPtr<IMFSample> frame;
                HRESULT hr = FAILED(com) ? com : sample(name, token.Get(), &frame);
                lock.lock();
                if (generation != generation_) continue;
                if (SUCCEEDED(hr)) events_->QueueEventParamUnk(MEMediaSample, GUID_NULL, S_OK, frame.Get());
                else events_->QueueEventParamVar(MEError, GUID_NULL, hr, nullptr);
            }
        } catch (...) {
            events_->QueueEventParamVar(MEError, GUID_NULL, E_FAIL, nullptr);
        }
        if (SUCCEEDED(com)) CoUninitialize();
    }

    ObjectLifetime lifetime_;
    ComPtr<IMFMediaEventQueue> events_;
    ComPtr<IMFStreamDescriptor> descriptor_;
    ComPtr<IMFMediaSource> parent_;
    std::mutex mutex_;
    std::condition_variable ready_;
    std::deque<ComPtr<IUnknown>> requests_;
    std::wstring name_;
    MF_STREAM_STATE state_ = MF_STREAM_STATE_STOPPED;
    unsigned generation_ = 0;
    bool closed_ = false;
    std::thread worker_;
};

class Source final : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
    ChainInterfaces<IMFMediaSourceEx, IMFMediaSource, IMFMediaEventGenerator>, IKsControl, FtmBase> {
public:
    HRESULT initialize(IMFAttributes* activation) {
        RETURN_IF_FAILED(MFCreateEventQueue(&events_));
        RETURN_IF_FAILED(MFCreateAttributes(&attributes_, 6));
        if (activation) RETURN_IF_FAILED(activation->CopyAllItems(attributes_.Get()));
        RETURN_IF_FAILED(attributes_->SetGUID(MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE,
                                               MF_DEVSOURCE_ATTRIBUTE_SOURCE_TYPE_VIDCAP_GUID));
        stream_ = Make<Stream>();
        if (!stream_) return E_OUTOFMEMORY;
        RETURN_IF_FAILED(stream_->initialize());
        ComPtr<IMFStreamDescriptor> descriptor;
        RETURN_IF_FAILED(stream_->GetStreamDescriptor(&descriptor));
        IMFStreamDescriptor* streams[] = {descriptor.Get()};
        RETURN_IF_FAILED(MFCreatePresentationDescriptor(1, streams, &presentation_));
        return presentation_->SelectStream(0);
    }

    EVENT_QUEUE_METHODS

    STDMETHODIMP GetCharacteristics(DWORD* flags) override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        if (!flags) return E_POINTER;
        *flags = MFMEDIASOURCE_IS_LIVE;
        return S_OK;
    }

    STDMETHODIMP CreatePresentationDescriptor(IMFPresentationDescriptor** outValue) override {
        std::lock_guard lock(mutex_);
        return closed_ ? MF_E_SHUTDOWN : presentation_->Clone(outValue);
    }

    STDMETHODIMP Start(IMFPresentationDescriptor* descriptor, const GUID* format,
                       const PROPVARIANT* position) override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        if (!descriptor || !position) return E_INVALIDARG;
        if (format && *format != GUID_NULL) return MF_E_UNSUPPORTED_TIME_FORMAT;
        if (position->vt != VT_EMPTY && (position->vt != VT_I8 || position->hVal.QuadPart != 0))
            return MF_E_INVALIDREQUEST;
        BOOL selected = FALSE;
        ComPtr<IMFStreamDescriptor> streamDescriptor;
        RETURN_IF_FAILED(descriptor->GetStreamDescriptorByIndex(0, &selected, &streamDescriptor));
        DWORD id;
        RETURN_IF_FAILED(streamDescriptor->GetStreamIdentifier(&id));
        if (!selected || id != 0) return MF_E_INVALIDREQUEST;
        if (!announced_) stream_->attach(this);
        auto event = announced_ ? MEUpdatedStream : MENewStream;
        announced_ = true;
        RETURN_IF_FAILED(events_->QueueEventParamUnk(event, GUID_NULL, S_OK, static_cast<IMFMediaStream2*>(stream_.Get())));
        RETURN_IF_FAILED(stream_->start(attributes_.Get()));
        PROPVARIANT timestamp{};
        timestamp.vt = VT_I8;
        timestamp.hVal.QuadPart = MFGetSystemTime();
        return events_->QueueEventParamVar(MESourceStarted, GUID_NULL, S_OK, &timestamp);
    }

    STDMETHODIMP Stop() override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        RETURN_IF_FAILED(stream_->stop());
        return events_->QueueEventParamVar(MESourceStopped, GUID_NULL, S_OK, nullptr);
    }

    STDMETHODIMP Pause() override { return MF_E_INVALID_STATE_TRANSITION; }

    STDMETHODIMP Shutdown() override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        closed_ = true;
        stream_->shutdown();
        return events_->Shutdown();
    }

    STDMETHODIMP GetSourceAttributes(IMFAttributes** outValue) override {
        std::lock_guard lock(mutex_);
        return closed_ ? MF_E_SHUTDOWN : attributes_.CopyTo(outValue);
    }

    STDMETHODIMP GetStreamAttributes(DWORD id, IMFAttributes** outValue) override {
        std::lock_guard lock(mutex_);
        if (closed_) return MF_E_SHUTDOWN;
        if (id != 0) return MF_E_INVALIDSTREAMNUMBER;
        ComPtr<IMFStreamDescriptor> descriptor;
        RETURN_IF_FAILED(stream_->GetStreamDescriptor(&descriptor));
        return descriptor.CopyTo(outValue);
    }

    STDMETHODIMP SetD3DManager(IUnknown*) override { return S_OK; }
    STDMETHODIMP KsProperty(PKSPROPERTY, ULONG, void*, ULONG, ULONG*) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); }
    STDMETHODIMP KsMethod(PKSMETHOD, ULONG, void*, ULONG, ULONG*) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); }
    STDMETHODIMP KsEvent(PKSEVENT, ULONG, void*, ULONG, ULONG*) override { return HRESULT_FROM_WIN32(ERROR_SET_NOT_FOUND); }

private:
    ObjectLifetime lifetime_;
    std::mutex mutex_;
    ComPtr<IMFMediaEventQueue> events_;
    ComPtr<IMFAttributes> attributes_;
    ComPtr<Stream> stream_;
    ComPtr<IMFPresentationDescriptor> presentation_;
    bool closed_ = false;
    bool announced_ = false;
};

class Activation final : public RuntimeClass<RuntimeClassFlags<ClassicCom>,
    ChainInterfaces<IMFActivate, IMFAttributes>, FtmBase> {
public:
    HRESULT initialize() { return MFCreateAttributes(&attributes_, 4); }

    STDMETHODIMP ActivateObject(REFIID iid, void** outValue) override {
        if (!outValue) return E_POINTER;
        *outValue = nullptr;
        std::lock_guard lock(mutex_);
        if (!source_) {
            auto source = Make<Source>();
            if (!source) return E_OUTOFMEMORY;
            RETURN_IF_FAILED(source->initialize(attributes_.Get()));
            source_ = std::move(source);
        }
        return source_.CopyTo(iid, outValue);
    }
    STDMETHODIMP DetachObject() override { return E_NOTIMPL; }
    STDMETHODIMP ShutdownObject() override { return E_NOTIMPL; }

#define ATTR(method, signature, args) STDMETHODIMP method signature override { return attributes_->method args; }
    ATTR(GetItem, (REFGUID k, PROPVARIANT* v), (k, v))
    ATTR(GetItemType, (REFGUID k, MF_ATTRIBUTE_TYPE* v), (k, v))
    ATTR(CompareItem, (REFGUID k, REFPROPVARIANT v, BOOL* r), (k, v, r))
    ATTR(Compare, (IMFAttributes* theirs, MF_ATTRIBUTES_MATCH_TYPE kind, BOOL* r), (theirs, kind, r))
    ATTR(GetUINT32, (REFGUID k, UINT32* v), (k, v))
    ATTR(GetUINT64, (REFGUID k, UINT64* v), (k, v))
    ATTR(GetDouble, (REFGUID k, double* v), (k, v))
    ATTR(GetGUID, (REFGUID k, GUID* v), (k, v))
    ATTR(GetStringLength, (REFGUID k, UINT32* n), (k, n))
    ATTR(GetString, (REFGUID k, LPWSTR v, UINT32 n, UINT32* actual), (k, v, n, actual))
    ATTR(GetAllocatedString, (REFGUID k, LPWSTR* v, UINT32* n), (k, v, n))
    ATTR(GetBlobSize, (REFGUID k, UINT32* n), (k, n))
    ATTR(GetBlob, (REFGUID k, UINT8* v, UINT32 n, UINT32* actual), (k, v, n, actual))
    ATTR(GetAllocatedBlob, (REFGUID k, UINT8** v, UINT32* n), (k, v, n))
    ATTR(GetUnknown, (REFGUID k, REFIID iid, LPVOID* v), (k, iid, v))
    ATTR(SetItem, (REFGUID k, REFPROPVARIANT v), (k, v))
    ATTR(DeleteItem, (REFGUID k), (k))
    ATTR(DeleteAllItems, (), ())
    ATTR(SetUINT32, (REFGUID k, UINT32 v), (k, v))
    ATTR(SetUINT64, (REFGUID k, UINT64 v), (k, v))
    ATTR(SetDouble, (REFGUID k, double v), (k, v))
    ATTR(SetGUID, (REFGUID k, REFGUID v), (k, v))
    ATTR(SetString, (REFGUID k, LPCWSTR v), (k, v))
    ATTR(SetBlob, (REFGUID k, const UINT8* v, UINT32 n), (k, v, n))
    ATTR(SetUnknown, (REFGUID k, IUnknown* v), (k, v))
    ATTR(LockStore, (), ())
    ATTR(UnlockStore, (), ())
    ATTR(GetCount, (UINT32* n), (n))
    ATTR(GetItemByIndex, (UINT32 i, GUID* k, PROPVARIANT* v), (i, k, v))
    ATTR(CopyAllItems, (IMFAttributes* dest), (dest))
#undef ATTR

private:
    ObjectLifetime lifetime_;
    std::mutex mutex_;
    ComPtr<IMFAttributes> attributes_;
    ComPtr<Source> source_;
};

class Factory final : public RuntimeClass<RuntimeClassFlags<ClassicCom>, IClassFactory, FtmBase> {
public:
    STDMETHODIMP CreateInstance(IUnknown* outer, REFIID iid, void** outValue) override {
        if (!outValue) return E_POINTER;
        *outValue = nullptr;
        if (outer) return CLASS_E_NOAGGREGATION;
        auto activate = Make<Activation>();
        if (!activate) return E_OUTOFMEMORY;
        RETURN_IF_FAILED(activate->initialize());
        return activate.CopyTo(iid, outValue);
    }

    STDMETHODIMP LockServer(BOOL lock) override {
        if (lock) ++objects;
        else --objects;
        return S_OK;
    }

private:
    ObjectLifetime lifetime_;
};
}

STDAPI DllGetClassObject(REFCLSID clsid, REFIID iid, void** outValue) {
    if (!outValue) return E_POINTER;
    *outValue = nullptr;
    CLSID expected;
    if (FAILED(CLSIDFromString(sourceId, &expected)) || clsid != expected) return CLASS_E_CLASSNOTAVAILABLE;
    auto factory = Make<Factory>();
    return factory ? factory.CopyTo(iid, outValue) : E_OUTOFMEMORY;
}

STDAPI DllCanUnloadNow() {
    return objects == 0 ? S_OK : S_FALSE;
}
