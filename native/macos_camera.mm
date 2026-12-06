#import <AVFoundation/AVFoundation.h>
#import <CoreVideo/CoreVideo.h>

#include <chrono>
#include <condition_variable>
#include <cstdint>
#include <cstring>
#include <memory>
#include <mutex>
#include <vector>

namespace {
constexpr int32_t missingDevice = static_cast<int32_t>(0xC00D36D5);
constexpr int32_t accessDenied = static_cast<int32_t>(0x80070005);
constexpr int32_t invalidArgument = static_cast<int32_t>(0x80070057);
constexpr int32_t captureFailed = static_cast<int32_t>(0x80004005);

struct Frames {
    std::mutex mutex;
    std::condition_variable changed;
    std::vector<uint8_t> pixels;
    unsigned width = 0, height = 0;
    uint64_t sequence = 0;
    bool failed = false;
};

NSArray<AVCaptureDevice*>* cameras() {
    NSMutableArray<AVCaptureDevice*>* inputs = [NSMutableArray array];
    // Include built-in, external and Continuity cameras on the supported OSes.
    for (AVCaptureDevice* device in [AVCaptureDevice devicesWithMediaType:AVMediaTypeVideo]) {
        if (device.connected &&
            [device.localizedName caseInsensitiveCompare:@"OBS Virtual Camera"] != NSOrderedSame)
            [inputs addObject:device];
    }
    return inputs;
}
}

@interface AnimeCamFrameDelegate : NSObject<AVCaptureVideoDataOutputSampleBufferDelegate>
- (instancetype)initWithFrames:(Frames*)frames;
@end

@implementation AnimeCamFrameDelegate {
    Frames* _frames;
}

- (instancetype)initWithFrames:(Frames*)frames {
    if ((self = [super init])) _frames = frames;
    return self;
}

- (void)captureOutput:(AVCaptureOutput*)output didOutputSampleBuffer:(CMSampleBufferRef)sample
       fromConnection:(AVCaptureConnection*)connection {
    CVImageBufferRef image = CMSampleBufferGetImageBuffer(sample);
    if (!image || CVPixelBufferGetPixelFormatType(image) != kCVPixelFormatType_32BGRA) return;

    const auto w = CVPixelBufferGetWidth(image);
    const auto h = CVPixelBufferGetHeight(image);
    const auto stride = CVPixelBufferGetBytesPerRow(image);
    if (w == 0 || h == 0 || w * h > 32 * 1024 * 1024 || stride < w * 4 ||
        CVPixelBufferLockBaseAddress(image, kCVPixelBufferLock_ReadOnly) != kCVReturnSuccess) return;

    auto* source = static_cast<const uint8_t*>(CVPixelBufferGetBaseAddress(image));
    if (!source) {
        CVPixelBufferUnlockBaseAddress(image, kCVPixelBufferLock_ReadOnly);
        return;
    }
    {
        std::lock_guard lock(_frames->mutex);
        try {
            _frames->pixels.resize(w * h * 4);
            for (size_t y = 0; y < h; ++y)
                std::memcpy(_frames->pixels.data() + y * w * 4, source + y * stride, w * 4);
            _frames->width = static_cast<unsigned>(w);
            _frames->height = static_cast<unsigned>(h);
            ++_frames->sequence;
        } catch (...) {
            _frames->failed = true;
        }
    }
    CVPixelBufferUnlockBaseAddress(image, kCVPixelBufferLock_ReadOnly);
    _frames->changed.notify_all();
}
@end

namespace {
struct Session {
    Frames frames;
    AVCaptureSession* capture = nil;
    AVCaptureVideoDataOutput* output = nil;
    AnimeCamFrameDelegate* delegate = nil;
    dispatch_queue_t queue = nil;

    ~Session() {
        [output setSampleBufferDelegate:nil queue:nil];
        [capture stopRunning];
        if (queue) dispatch_sync(queue, ^{});
    }
};

int32_t openDevice(int index, const char* identifier, void** result) {
    if (!result || (!identifier && index < 0)) return invalidArgument;
    *result = nullptr;
    @autoreleasepool {
        try {
            if ([AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeVideo] != AVAuthorizationStatusAuthorized)
                return accessDenied;

            NSArray<AVCaptureDevice*>* inputs = cameras();
            AVCaptureDevice* chosen = nil;
            if (identifier) {
                NSString* requested = [NSString stringWithUTF8String:identifier];
                for (AVCaptureDevice* device in inputs) {
                    if ([device.uniqueID isEqualToString:requested]) {
                        chosen = device;
                        break;
                    }
                }
            } else if (static_cast<NSUInteger>(index) < inputs.count) {
                chosen = inputs[index];
            }
            if (!chosen) return missingDevice;
            auto session = std::make_unique<Session>();
            AVCaptureDeviceInput* source = [AVCaptureDeviceInput deviceInputWithDevice:chosen error:nullptr];
            if (!source) return chosen.connected ? captureFailed : missingDevice;
            session->capture = [[AVCaptureSession alloc] init];
            session->output = [[AVCaptureVideoDataOutput alloc] init];
            session->output.alwaysDiscardsLateVideoFrames = YES;
            session->output.videoSettings = @{
                (__bridge NSString*)kCVPixelBufferPixelFormatTypeKey: @(kCVPixelFormatType_32BGRA)
            };

            [session->capture beginConfiguration];
            if (![session->capture canAddInput:source] || ![session->capture canAddOutput:session->output]) {
                [session->capture commitConfiguration];
                return captureFailed;
            }
            [session->capture addInput:source];
            if ([session->capture canSetSessionPreset:AVCaptureSessionPreset1280x720])
                session->capture.sessionPreset = AVCaptureSessionPreset1280x720;
            [session->capture addOutput:session->output];
            [session->capture commitConfiguration];

            session->queue = dispatch_queue_create("com.teleportationcam.capture", DISPATCH_QUEUE_SERIAL);
            session->delegate = [[AnimeCamFrameDelegate alloc] initWithFrames:&session->frames];
            [session->output setSampleBufferDelegate:session->delegate queue:session->queue];
            [session->capture startRunning];
            if (!session->capture.running) return captureFailed;
            *result = session.release();
            return 0;
        } catch (...) {
            return captureFailed;
        }
    }
}
}

extern "C" int32_t ac_list(void (*visit)(const char*, const char*)) {
    if (!visit) return invalidArgument;
    @autoreleasepool {
        for (AVCaptureDevice* device in cameras())
            visit(device.uniqueID.UTF8String, device.localizedName.UTF8String);
    }
    return 0;
}

extern "C" int ac_camera_permission() {
    switch ([AVCaptureDevice authorizationStatusForMediaType:AVMediaTypeVideo]) {
        case AVAuthorizationStatusAuthorized: return 1;
        case AVAuthorizationStatusNotDetermined: return 0;
        default: return -1;
    }
}

extern "C" void ac_request_camera_permission() {
    [AVCaptureDevice requestAccessForMediaType:AVMediaTypeVideo completionHandler:^(BOOL granted) {
        // The UI rechecks the system's permission status.
        (void)granted;
    }];
}

extern "C" int32_t ac_open(int index, void** result) {
    return openDevice(index, nullptr, result);
}

extern "C" int32_t ac_open_device(const char* identifier, void** result) {
    if (!identifier || !*identifier) return invalidArgument;
    return openDevice(0, identifier, result);
}

extern "C" int32_t ac_frame(void* handle, uint64_t after, unsigned timeout, uint8_t* output,
                           unsigned capacity, unsigned* width, unsigned* height, uint64_t* sequence) {
    if (!handle || !width || !height || !sequence) return invalidArgument;
    auto& frames = static_cast<Session*>(handle)->frames;
    std::unique_lock lock(frames.mutex);
    frames.changed.wait_for(lock, std::chrono::milliseconds(timeout), [&] {
        return frames.sequence > after || frames.failed;
    });
    if (frames.failed) return captureFailed;
    if (frames.sequence <= after) return 1;
    *width = frames.width;
    *height = frames.height;
    *sequence = frames.sequence;
    if (!output || capacity < frames.pixels.size()) return 2;
    std::memcpy(output, frames.pixels.data(), frames.pixels.size());
    return 0;
}

extern "C" void ac_close(void* handle) {
    @autoreleasepool {
        delete static_cast<Session*>(handle);
    }
}
