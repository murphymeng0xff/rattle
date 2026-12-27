import Foundation

#if !NATIVE_APPROVAL || !NATIVE_REPLAY
#error("The page requires both native Rattle gates")
#endif

struct ApprovalQueueEntry {
    var demo: ApprovalDemo
    let video: Video
    var decision = "none"
    var evidence = "none"
    #if NATIVE_GRADE
    var purpose = "unknown"
    var grade: UInt8? = nil
    #endif
    var request: Request { demo.replay.current!.request }
}

// Each entry keeps its own existing replay/approval state. The allocator only
// issues distinct process-local tokens; value copies cannot share mutations.
struct ApprovalQueue {
    private var allocator = ApprovalDemo()
    private let runID = UUID().uuidString
    private(set) var entries: [String: ApprovalQueueEntry] = [:]
    private(set) var order: [String] = []
    private(set) var selected: String?

    mutating func submit(_ video: Video) throws {
        guard order.count < 128 else { throw CLIError.invalid("fixture limit reached; restart demo") }
        let request = allocator.play(video.title)
        let key = "\(runID)-\(request.number)"
        entries[key] = ApprovalQueueEntry(demo: allocator, video: video)
        order.append(key)
        selected = key
    }

    var contents: [Video] { order.map { entries[$0]!.video } }

    mutating func restore(_ videos: [Video]) throws {
        for video in videos {
            guard try OfflineSyntheticRules().classify(video).purpose != 0 else {
                throw CLIError.invalid("store accepts only fixed synthetic samples")
            }
            try submit(video) // Fresh approval/replay state and this run's IDs.
        }
        selected = nil // Never restore an active selection or a permit.
    }

    mutating func select(_ key: String) -> Bool {
        guard entries[key] != nil else { return false }
        selected = key
        return true
    }

    #if NATIVE_GRADE
    // Explain a denied permit only. Never attribute the selected row's
    // approval or assessment to a stale or unselected target.
    func denialReasons(_ key: String, permitted: Bool) -> [String] {
        if permitted { return [] }
        guard selected == key, let entry = entries[key], let current = entry.demo.replay.current else {
            return ["request_mismatch"]
        }
        var reasons: [String] = []
        if entry.decision != "approved" { reasons.append("not_approved") }
        if !current.completed || current.result != 0 { reasons.append("purpose_not_allowed") }
        if entry.grade != 1 {
            reasons.append(entry.grade == 0 ? "grade_unsuitable" : "grade_unconfirmed")
        }
        return reasons.isEmpty ? ["native_denied"] : reasons
    }

    mutating func reassessPurpose(_ key: String) -> String? {
        guard var entry = entries[key], let index = order.firstIndex(of: key),
              entry.decision != "rejected", entry.decision != "revoked" else { return nil }
        // Reuse Replay.retry through ApprovalDemo: fresh request number,
        // pending native policy result and cleared private teacher approval.
        let request = entry.demo.retry()
        let replacement = "\(runID)-r\(request.session)-\(request.number)"
        entry.decision = "none"
        entry.evidence = "none"
        entry.purpose = "unknown"
        entry.grade = nil
        entries.removeValue(forKey: key)
        entries[replacement] = entry
        order[index] = replacement
        if selected == key { selected = replacement }
        return replacement
    }
    #endif

    mutating func apply(_ action: String, to key: String) throws -> Bool {
        guard var entry = entries[key] else { return false }
        let accepted: Bool
        switch action {
        #if NATIVE_GRADE
        case "purpose-educational", "purpose-noneducational", "purpose-unknown":
            if action == "purpose-unknown" {
                accepted = entry.demo.replay.current?.completed == false
            } else {
                accepted = entry.demo.suggest(entry.request, purpose: action == "purpose-educational" ? 1 : 2)
            }
            if accepted {
                entry.purpose = String(action.dropFirst(8))
                entry.evidence = "explicit-synthetic-teacher-purpose-fixture"
            }
        case "grade-suitable", "grade-unsuitable", "grade-unknown":
            let grade: UInt8 = action == "grade-suitable" ? 1 : (action == "grade-unsuitable" ? 0 : 2)
            if entry.grade != grade && entry.demo.invalidateGradeApproval(entry.request) {
                entry.decision = "none"
            }
            entry.grade = grade
            accepted = true
        #endif
        case "suggest":
            #if NATIVE_GRADE
            throw CLIError.invalid("record purpose and grade independently in this optional fixture")
            #else
            let result = try OfflineSyntheticRules().classify(entry.video)
            accepted = entry.demo.suggest(entry.request, purpose: result.purpose)
            if accepted { entry.evidence = result.evidence ?? "none" }
            #endif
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
        #if NATIVE_GRADE
        return entry.demo.simulatedPermit(for: entry.request, gradeSuitable: entry.grade) != nil
        #else
        return entry.demo.simulatedPermit(for: entry.request) != nil
        #endif
    }

    func snapshot(_ key: String) -> [String: Any] {
        let entry = entries[key]!, current = entry.demo.replay.current!
        let permitted = permit(key)
        var state: [String: Any] = ["request": key, "number": String(entry.request.number), "session": String(entry.request.session),
                "sample": entry.video.title, "status": current.completed ? "classified" : "pending",
                "policy_result": Int(current.result), "approval": entry.decision,
                "evidence": entry.evidence, "simulated_permit": permitted, "selected": selected == key]
        #if NATIVE_GRADE
        state["denial_reasons"] = denialReasons(key, permitted: permitted)
        state["purpose"] = entry.purpose
        state["grade"] = entry.grade.map { $0 == 1 ? "suitable" : ($0 == 0 ? "unsuitable" : "unknown") } ?? "missing"
        #endif
        return state
    }
}

// One serial process owns the queue. HTTP supplies only fixture events and IDs,
// never caller-asserted approval or classification flags.
@main struct EducationWebHost {
    static func main() throws {
        let args = Array(CommandLine.arguments.dropFirst())
        if args == ["--self-test"] {
            print("native web host ready")
            return
        }
        let store: URL?
        if args.isEmpty { store = nil }
        else if args.count == 2 && args[0] == "--queue-store" {
            store = URL(fileURLWithPath: args[1])
        } else { throw CLIError.invalid("usage: education-swift [--queue-store SYNTHETIC_CONTENTS.json]") }
        var queue = ApprovalQueue()
        if let store, FileManager.default.fileExists(atPath: store.path) {
            let videos = try JSONDecoder().decode([Video].self, from: Data(contentsOf: store))
            try queue.restore(videos)
        }
        while let line = readLine() {
            do {
                guard let data = line.data(using: .utf8),
                      let input = try JSONSerialization.jsonObject(with: data) as? [String: String],
                      let action = input["action"] else { throw CLIError.invalid("invalid event") }
                var accepted = false
                #if NATIVE_GRADE
                var reassessed: String?
                #endif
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
                    var updated = queue
                    try updated.submit(video)
                    if let store {
                        let encoder = JSONEncoder()
                        encoder.outputFormatting = [.sortedKeys, .prettyPrinted]
                        // Only title/description in array order. No IDs, decision,
                        // selection, classification result or permit is encoded.
                        try encoder.encode(updated.contents).write(to: store, options: .atomic)
                    }
                    queue = updated
                    accepted = true
                case "select": accepted = queue.select(target)
                case "suggest", "approve", "reject", "revoke": accepted = try queue.apply(action, to: target)
                #if NATIVE_GRADE
                case "reassess-purpose":
                    reassessed = queue.reassessPurpose(target)
                    accepted = reassessed != nil
                case "purpose-educational", "purpose-noneducational", "purpose-unknown",
                     "grade-suitable", "grade-unsuitable", "grade-unknown":
                    accepted = try queue.apply(action, to: target)
                #endif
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
                #if NATIVE_GRADE
                output["grade_gate"] = true
                if action == "permit" {
                    output["target_denial_reasons"] = queue.denialReasons(target, permitted: accepted)
                }
                output["native_path"] = "education → replay_matches → approval_permit → approval_grade_permit"
                if let reassessed { output["reassessed_request"] = reassessed }
                #endif
                emit(output)
            } catch { emit(["error": String(describing: error)]) }
        }
    }

    static func emit(_ value: [String: Any]) {
        let data = try! JSONSerialization.data(withJSONObject: value, options: [.sortedKeys])
        FileHandle.standardOutput.write(data + Data([10]))
    }
}
