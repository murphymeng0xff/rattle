import Foundation

#if !NATIVE_APPROVAL || !NATIVE_REPLAY
#error("The page requires both native Rattle gates")
#endif

// One serial process owns all state. HTTP never supplies approval flags or
// classification labels; it only selects fixed synthetic fixture events.
@main struct EducationWebHost {
    static func main() throws {
        if CommandLine.arguments.dropFirst() == ["--self-test"] {
            print("native web host ready")
            return
        }
        var demo = ApprovalDemo()
        var requests: [String: Request] = [:]
        var fixtures: [String: Video] = [:]
        var decision = "none"
        var evidence = "none"
        while let line = readLine() {
            do {
                guard let data = line.data(using: .utf8),
                      let input = try JSONSerialization.jsonObject(with: data) as? [String: String],
                      let action = input["action"] else { throw CLIError.invalid("invalid event") }
                var accepted = false
                let target = input["request"].flatMap { requests[$0] }
                switch action {
                case "state": accepted = true
                case "submit":
                    let video: Video
                    switch input["sample"] {
                    case "algebra": video = Video(title: "Synthetic algebra lesson", description: "Worked example: solve 2x + 3 = 7.")
                    case "dance": video = Video(title: "Synthetic dance clip", description: "Entertainment-only dance montage.")
                    default: throw CLIError.invalid("select a synthetic sample")
                    }
                    // Keep bounded fixture history for deliberate stale-event checks.
                    if requests.count >= 128 { throw CLIError.invalid("fixture limit reached; restart demo") }
                    let request = demo.play(video.title)
                    let key = String(request.number)
                    requests[key] = request
                    fixtures[key] = video
                    decision = "none"
                    evidence = "none"
                    accepted = true
                case "suggest":
                    if let target, let video = fixtures[String(target.number)] {
                        let result = try OfflineSyntheticRules().classify(video)
                        accepted = demo.suggest(target, purpose: result.purpose)
                        if accepted { evidence = result.evidence ?? "none" }
                    }
                case "approve", "reject":
                    if let target {
                        accepted = demo.trustedFixtureTeacher(target, decision: action == "approve" ? .approve : .reject)
                        if accepted { decision = action == "approve" ? "approved" : "rejected" }
                    }
                case "revoke":
                    if let target {
                        accepted = demo.revoke(target)
                        if accepted { decision = "revoked" }
                    }
                case "permit": accepted = target.map { demo.simulatedPermit(for: $0) != nil } ?? false
                default: throw CLIError.invalid("unknown event")
                }
                let current = demo.replay.current
                let output: [String: Any] = [
                    "event": action, "accepted": accepted,
                    "request": current.map { String($0.request.number) } as Any? ?? NSNull(),
                    "session": current.map { String($0.request.session) } as Any? ?? NSNull(),
                    "sample": current?.video as Any? ?? NSNull(),
                    "status": current == nil ? "idle" : current!.completed ? "classified" : "pending",
                    "policy_result": current.map { Int($0.result) } as Any? ?? NSNull(),
                    "approval": decision, "evidence": evidence,
                    "simulated_permit": current.map { demo.simulatedPermit(for: $0.request) != nil } ?? false,
                    "target_permit": target.map { demo.simulatedPermit(for: $0) != nil } ?? false,
                    "native_path": "education → replay_matches → approval_permit",
                    "real_playback": false, "production_authentication": false]
                emit(output)
            } catch { emit(["error": String(describing: error)]) }
        }
    }

    static func emit(_ value: [String: Any]) {
        let data = try! JSONSerialization.data(withJSONObject: value, options: [.sortedKeys])
        FileHandle.standardOutput.write(data + Data([10]))
    }
}
