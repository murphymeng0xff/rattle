import Foundation

// All teacher events below originate in this trusted, synthetic test fixture.
// This is not authentication, an authorization service, or a real player.
enum FixtureTeacherDecision { case approve, reject }

struct SimulatedPlaybackPermit: Equatable {
    let request: Request
}

struct ApprovalDemo {
    private(set) var replay = Replay()
    private var teacherDecision: FixtureTeacherDecision?

    mutating func play(_ video: String, app: UInt8 = 7) -> Request {
        teacherDecision = nil
        return replay.play(video, app: app)
    }

    mutating func retry() -> Request {
        teacherDecision = nil
        return replay.retry()
    }

    @discardableResult
    mutating func suggest(_ request: Request, purpose: UInt8) -> Bool {
        replay.receive(request, purpose: purpose)
    }

    // The fixture supplies teacher identity by construction, never by a label
    // from a classifier or a caller-provided JSON assertion. First decision wins.
    @discardableResult
    mutating func trustedFixtureTeacher(_ request: Request,
                                       decision: FixtureTeacherDecision) -> Bool {
        guard let current = replay.current, current.request.matches(request),
              teacherDecision == nil else { return false }
        teacherDecision = decision
        return true
    }

    func simulatedPermit(for request: Request) -> SimulatedPlaybackPermit? {
        guard let current = replay.current, current.request.matches(request),
              current.completed, current.result == 0,
              teacherDecision == .approve else { return nil }
        return SimulatedPlaybackPermit(request: current.request)
    }
}

@main struct EducationApprovalCLI {
    static func main() throws {
        guard Array(CommandLine.arguments.dropFirst()) == ["--synthetic-demo"] else {
            print("usage: education-swift --synthetic-demo (trusted fixtures; no real playback or production authentication)")
            exit(2)
        }
        var demo = ApprovalDemo()
        var checks = 0
        func check(_ name: String, _ condition: @autoclosure () -> Bool) {
            precondition(condition(), name)
            checks += 1
            print("\(name) passed")
        }
        func snapshot(_ event: String, _ request: Request) throws {
            let output: [String: Any] = [
                "event": event, "session": request.session, "request": request.number,
                "video": request.video, "native_policy_result": Int(demo.replay.current!.result),
                "simulated_playback_permit": demo.simulatedPermit(for: request) != nil,
                "teacher_identity": "trusted-synthetic-fixture-only",
                "production_authentication": false, "real_playback": false]
            print(String(decoding: try JSONSerialization.data(withJSONObject: output,
                         options: [.sortedKeys]), as: UTF8.self))
        }

        let video = Video(title: "Synthetic algebra lesson",
                          description: "Worked example: solve 2x + 3 = 7.")
        let a = demo.play(video.title)
        check("pending-no-permit", demo.simulatedPermit(for: a) == nil)
        try snapshot("pending", a)
        let classification = try OfflineSyntheticRules().classify(video)
        check("suggestion-accepted", demo.suggest(a, purpose: classification.purpose))
        check("educational-suggestion-is-not-approval", demo.replay.current?.result == 0 &&
              demo.simulatedPermit(for: a) == nil)
        try snapshot("educational-suggestion-awaits-teacher", a)

        let wrongVideo = Request(session: a.session, number: a.number, video: "synthetic-other")
        check("wrong-video-approval-rejected", !demo.trustedFixtureTeacher(wrongVideo, decision: .approve))
        let wrongSession = Request(session: a.session ^ (1 << 63), number: a.number, video: a.video)
        check("full-width-stale-session-rejected", !demo.trustedFixtureTeacher(wrongSession, decision: .approve))
        let wrongNumber = Request(session: a.session, number: a.number ^ (1 << 63), video: a.video)
        check("full-width-stale-number-rejected", !demo.trustedFixtureTeacher(wrongNumber, decision: .approve))
        check("matching-teacher-approved", demo.trustedFixtureTeacher(a, decision: .approve))
        check("matching-approved-allow-permit", demo.simulatedPermit(for: a)?.request == a)
        try snapshot("explicit-teacher-approval", a)

        let b = demo.play("Synthetic dance clip")
        check("switch-invalidates-old-permit", demo.simulatedPermit(for: a) == nil &&
              demo.simulatedPermit(for: b) == nil)
        check("old-approval-after-switch-rejected", !demo.trustedFixtureTeacher(a, decision: .approve))
        check("noneducational-suggestion", demo.suggest(b, purpose: 2))
        check("approve-cannot-override-policy-deny", demo.trustedFixtureTeacher(b, decision: .approve) &&
              demo.replay.current?.result == 1 && demo.simulatedPermit(for: b) == nil)
        try snapshot("policy-deny-despite-teacher", b)

        let c = demo.play(video.title)
        check("return-to-same-video-old-approval-rejected", !demo.trustedFixtureTeacher(a, decision: .approve))
        check("new-educational-suggestion", demo.suggest(c, purpose: 1))
        check("teacher-rejection-accepted", demo.trustedFixtureTeacher(c, decision: .reject))
        check("rejection-no-permit", demo.simulatedPermit(for: c) == nil)
        check("conflicting-second-decision-rejected", !demo.trustedFixtureTeacher(c, decision: .approve))
        try snapshot("teacher-rejected", c)

        let retry = demo.retry()
        check("retry-invalidates-teacher-and-result", demo.simulatedPermit(for: retry) == nil &&
              !demo.trustedFixtureTeacher(c, decision: .approve))
        check("teacher-before-classification", demo.trustedFixtureTeacher(retry, decision: .approve))
        check("approved-but-classification-pending-no-permit", demo.simulatedPermit(for: retry) == nil)
        try snapshot("approved-but-classification-pending", retry)
        check("retry-matching-suggestion", demo.suggest(retry, purpose: 1))
        check("retry-both-gates-permit", demo.simulatedPermit(for: retry)?.request == retry)

        let other = demo.play("synthetic-other-app", app: 9)
        check("other-app-suggestion", demo.suggest(other, purpose: 1))
        check("preserve-is-not-allow", demo.trustedFixtureTeacher(other, decision: .approve) &&
              demo.replay.current?.result == 2 && demo.simulatedPermit(for: other) == nil)
        let unsupported = demo.play("synthetic-unsupported")
        check("unsupported-suggestion", demo.suggest(unsupported, purpose: 255))
        check("unsupported-is-not-allow", demo.trustedFixtureTeacher(unsupported, decision: .approve) &&
              demo.replay.current?.result == 4 && demo.simulatedPermit(for: unsupported) == nil)
        print("synthetic approval checks=\(checks) passed")
    }
}
