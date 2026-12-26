import Foundation

#if !NATIVE_APPROVAL || !NATIVE_REPLAY
#error("The page requires both native Rattle gates")
#endif

struct ApprovalQueueEntry {
    var demo: ApprovalDemo
    let video: Video
    var decision = "none"
    var evidence = "none"
    var request: Request { demo.replay.current!.request }
}

// Each entry keeps its own existing replay/approval state. The allocator only
// issues distinct process-local tokens; value copies cannot share mutations.
struct ApprovalQueue {
    private var allocator = ApprovalDemo()
    private(set) var entries: [String: ApprovalQueueEntry] = [:]
    private(set) var order: [String] = []
    private(set) var selected: String?

    mutating func submit(_ video: Video) throws {
        guard order.count < 128 else { throw CLIError.invalid("fixture limit reached; restart demo") }
        let request = allocator.play(video.title)
        let key = String(request.number)
        entries[key] = ApprovalQueueEntry(demo: allocator, video: video)
        order.append(key)
        selected = key
    }

    mutating func select(_ key: String) -> Bool {
        guard entries[key] != nil else { return false }
        selected = key
        return true
    }

    mutating func apply(_ action: String, to key: String) throws -> Bool {
        guard var entry = entries[key] else { return false }
        let accepted: Bool
        switch action {
        case "suggest":
            let result = try OfflineSyntheticRules().classify(entry.video)
            accepted = entry.demo.suggest(entry.request, purpose: result.purpose)
            if accepted { entry.evidence = result.evidence ?? "none" }
        case "approve", "reject":
            accepted = entry.demo.trustedFixtureTeacher(entry.request, decision: action == "approve" ? .approve : .reject)
            if accepted { entry.decision = action == "approve" ? "approved" : "rejected" }
        case "revoke":
            accepted = entry.demo.revoke(entry.request)
            if accepted { entry.decision = "revoked" }
        default: throw CLIError.invalid("unknown queue event")
        }
        entries[key] = entry
        return accepted
    }

    func permit(_ key: String) -> Bool {
        // Selection is an additional host condition, never a substitute for
        // the native gate. Unselected media URLs cannot consume another row's
        // approval; selected rows still traverse the original native path.
        guard selected == key, let entry = entries[key] else { return false }
        return entry.demo.simulatedPermit(for: entry.request) != nil
    }

    func snapshot(_ key: String) -> [String: Any] {
        let entry = entries[key]!, current = entry.demo.replay.current!
        return ["request": key, "session": String(entry.request.session),
                "sample": entry.video.title, "status": current.completed ? "classified" : "pending",
                "policy_result": Int(current.result), "approval": entry.decision,
                "evidence": entry.evidence, "simulated_permit": permit(key), "selected": selected == key]
    }
}

// One serial process owns the queue. HTTP supplies only fixture events and IDs,
// never caller-asserted approval or classification flags.
@main struct EducationWebHost {
    static func main() throws {
        if CommandLine.arguments.dropFirst() == ["--self-test"] {
            print("native web host ready")
            return
        }
        var queue = ApprovalQueue()
        while let line = readLine() {
            do {
                guard let data = line.data(using: .utf8),
                      let input = try JSONSerialization.jsonObject(with: data) as? [String: String],
                      let action = input["action"] else { throw CLIError.invalid("invalid event") }
                var accepted = false
                let target = input["request"] ?? ""
                switch action {
                case "state": accepted = true
                case "submit":
                    let video: Video
                    switch input["sample"] {
                    case "algebra": video = Video(title: "Synthetic algebra lesson", description: "Worked example: solve 2x + 3 = 7.")
                    case "dance": video = Video(title: "Synthetic dance clip", description: "Entertainment-only dance montage.")
                    default: throw CLIError.invalid("select a synthetic sample")
                    }
                    try queue.submit(video)
                    accepted = true
                case "select": accepted = queue.select(target)
                case "suggest", "approve", "reject", "revoke": accepted = try queue.apply(action, to: target)
                case "permit": accepted = queue.permit(target)
                default: throw CLIError.invalid("unknown event")
                }
                var output: [String: Any] = queue.selected.map { queue.snapshot($0) } ?? [
                    "request": NSNull(), "session": NSNull(), "sample": NSNull(),
                    "status": "idle", "policy_result": NSNull(), "approval": "none",
                    "evidence": "none", "simulated_permit": false]
                output.merge([
                    "event": action, "accepted": accepted,
                    "target_permit": queue.permit(target),
                    "queue": queue.order.map { queue.snapshot($0) },
                    "native_path": "education → replay_matches → approval_permit",
                    "real_playback": false, "production_authentication": false], uniquingKeysWith: { _, new in new })
                emit(output)
            } catch { emit(["error": String(describing: error)]) }
        }
    }

    static func emit(_ value: [String: Any]) {
        let data = try! JSONSerialization.data(withJSONObject: value, options: [.sortedKeys])
        FileHandle.standardOutput.write(data + Data([10]))
    }
}
