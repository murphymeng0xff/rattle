// Swift owns playback state. Rattle supplies policy and optionally ID matching.
// Tokens originate here and must be echoed by a synthetic classification event.
// State access must be serial; education_concurrent.swift supplies actor isolation.
struct Request: Equatable, Sendable {
    let session: UInt64
    let number: UInt64
    let video: String

    func matches(_ incoming: Request) -> Bool {
        #if NATIVE_REPLAY
        return replay_matches(session, number, incoming.session, incoming.number) == 1
            && video == incoming.video
        #else
        return self == incoming
        #endif
    }
}

struct Playback: Equatable, Sendable {
    let session: UInt64
    let video: String
    let app: UInt8
    var request: Request
    var completed = false
    var result: UInt8
}

struct Replay {
    private var session: UInt64 = 0
    private var requestNumber: UInt64 = 0
    private(set) var current: Playback?
    private(set) var policyCalls = 0
    // Count accepted completed results, not enforcement actions. Pending is symbolic.
    private(set) var decisions = 0

    private mutating func policy(_ app: UInt8, _ purpose: UInt8) -> UInt8 {
        policyCalls += 1
        return education(app, purpose)
    }

    mutating func play(_ video: String, app: UInt8 = 7) -> Request {
        session += 1 // Checked arithmetic: never silently reuse an identity.
        requestNumber += 1
        let token = Request(session: session, number: requestNumber, video: video)
        let pending = policy(app, 0)
        current = Playback(session: session, video: video, app: app,
                           request: token, result: pending)
        return token
    }

    mutating func retry() -> Request {
        guard var playback = current else { preconditionFailure("no playback") }
        requestNumber += 1
        let token = Request(session: playback.session, number: requestNumber,
                            video: playback.video)
        playback.request = token
        playback.completed = false
        playback.result = policy(playback.app, 0)
        current = playback
        return token
    }

    @discardableResult
    mutating func receive(_ token: Request, purpose: UInt8) -> Bool {
        guard var playback = current, playback.request.matches(token),
              !playback.completed else { return false }
        // A pending notification is not a completed classification result.
        guard purpose != 0 else { return false }
        playback.result = policy(playback.app, purpose)
        playback.completed = true
        current = playback
        decisions += 1
        return true
    }
}

#if !CONCURRENT_REPLAY
@main struct SerialChecks {
    static func main() {
        var replay = Replay()
        var checks = 0
        func check(_ name: String, _ condition: @autoclosure () -> Bool) {
            precondition(condition(), name)
            checks += 1
            print("\(name) passed")
        }

        // Rejected events must preserve the entire playback and both counters.
        func reject(_ name: String, _ token: Request, purpose: UInt8) {
            let before = replay.current
            let calls = replay.policyCalls
            let decisions = replay.decisions
            let accepted = replay.receive(token, purpose: purpose)
            check(name, !accepted && replay.current == before &&
                  replay.policyCalls == calls && replay.decisions == decisions)
        }

        let oldA = replay.play("synthetic-A")
        check("initial-pending", replay.current?.result == 3 && replay.decisions == 0)
        let b = replay.play("synthetic-B")
        reject("late-A-while-B-pending", oldA, purpose: 2)
        #if NATIVE_REPLAY
        // Same pending B and single-field substitutions as ReplayModel.stale_examples.
        reject("stale-session-only", Request(session: oldA.session, number: b.number,
               video: b.video), purpose: 1)
        reject("stale-number-only", Request(session: b.session, number: oldA.number,
               video: b.video), purpose: 1)
        reject("stale-video-only", Request(session: b.session, number: b.number,
               video: oldA.video), purpose: 1)
        let highBit: UInt64 = 1 << 63
        reject("session-bit-63", Request(session: b.session ^ highBit, number: b.number,
               video: b.video), purpose: 1)
        reject("number-bit-63", Request(session: b.session, number: b.number ^ highBit,
               video: b.video), purpose: 1)
        #endif
        reject("pending-is-not-completion", b, purpose: 0)
        check("current-B-allow", replay.receive(b, purpose: 1) && replay.current?.result == 0 &&
              replay.current?.completed == true && replay.policyCalls == 3 && replay.decisions == 1)
        reject("duplicate-B", b, purpose: 1)
        reject("conflicting-duplicate-B", b, purpose: 2)
        reject("late-A-after-B-decision", oldA, purpose: 2)

        let newA = replay.play("synthetic-A")
        check("return-A-new-session-pending", newA.session != oldA.session &&
              replay.current?.result == 3 && replay.current?.completed == false)
        reject("old-A-same-video-new-session", oldA, purpose: 2)
        reject("forged-request-number", Request(session: newA.session,
               number: newA.number + 100, video: newA.video), purpose: 1)
        reject("mismatched-video", Request(session: newA.session,
               number: newA.number, video: "synthetic-B"), purpose: 1)
        let retryA = replay.retry()
        reject("superseded-request-same-session", newA, purpose: 1)
        check("current-A-deny", replay.receive(retryA, purpose: 2) && replay.current?.result == 1)
        reject("duplicate-A", retryA, purpose: 2)

        let unsupported = replay.play("synthetic-unsupported")
        check("current-unsupported", replay.receive(unsupported, purpose: 255) &&
              replay.current?.result == 4)
        let other = replay.play("synthetic-other-app", app: 9)
        check("other-app-preserve-pending", replay.current?.result == 2)
        check("current-other-app-preserve", replay.receive(other, purpose: 2) &&
              replay.current?.result == 2)
        check("accepted-result-and-call-count", replay.decisions == 4 && replay.policyCalls == 10)
        print("synthetic replay checks=\(checks) passed")
    }
}
#endif
