// Original moving geometric test pattern, with no audio input or audio track.
// Compile using the existing Apple SDK; output belongs in authorized scratch.
import AVFoundation
import CoreVideo
import Foundation

@main struct SyntheticVideo {
    static func main() throws {
        guard CommandLine.arguments.count == 2 else {
            fatalError("usage: synthetic-video NEW_OUTPUT.mp4")
        }
        let url = URL(fileURLWithPath: CommandLine.arguments[1])
        precondition(!FileManager.default.fileExists(atPath: url.path), "refuse overwrite")
        let width = 320, height = 180, fps: Int32 = 24, frames = 288
        let writer = try AVAssetWriter(outputURL: url, fileType: .mp4)
        writer.shouldOptimizeForNetworkUse = true
        let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
            AVVideoCodecKey: AVVideoCodecType.h264,
            AVVideoWidthKey: width, AVVideoHeightKey: height])
        let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input,
            sourcePixelBufferAttributes: [kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32ARGB,
                                          kCVPixelBufferWidthKey as String: width,
                                          kCVPixelBufferHeightKey as String: height])
        writer.add(input)
        guard writer.startWriting() else { throw writer.error! }
        writer.startSession(atSourceTime: .zero)
        for frame in 0..<frames {
            while !input.isReadyForMoreMediaData {
                guard writer.status == .writing else { throw writer.error! }
                Thread.sleep(forTimeInterval: 0.002)
            }
            var buffer: CVPixelBuffer?
            precondition(CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &buffer) == kCVReturnSuccess)
            CVPixelBufferLockBaseAddress(buffer!, [])
            let base = CVPixelBufferGetBaseAddress(buffer!)!.assumingMemoryBound(to: UInt8.self)
            let stride = CVPixelBufferGetBytesPerRow(buffer!)
            for y in 0..<height {
                for x in 0..<width {
                    let i = y * stride + x * 4
                    let square = abs(x - (frame * 3 % width)) < 24 && abs(y - height / 2) < 24
                    base[i] = 255
                    base[i + 1] = square ? 245 : UInt8(20 + y / 3)
                    base[i + 2] = square ? 170 : UInt8(35 + x / 4)
                    base[i + 3] = square ? 45 : 100
                }
            }
            CVPixelBufferUnlockBaseAddress(buffer!, [])
            guard adaptor.append(buffer!, withPresentationTime: CMTime(value: Int64(frame), timescale: fps)) else {
                throw writer.error!
            }
        }
        input.markAsFinished()
        let done = DispatchSemaphore(value: 0)
        writer.finishWriting { done.signal() }
        done.wait()
        guard writer.status == .completed else { throw writer.error! }
        let asset = AVURLAsset(url: url)
        precondition(asset.tracks(withMediaType: .video).count == 1)
        precondition(asset.tracks(withMediaType: .audio).isEmpty)
        print("original synthetic video: video_tracks=1 audio_tracks=0 frames=\(frames) fps=\(fps) duration=\(CMTimeGetSeconds(asset.duration))")
    }
}
