// Only correlation/state isolation lives here; policy remains the linked Rattle export.
struct Snapshot: Equatable, Sendable {
    let current: Playback?
    let calls: Int
    let decisions: Int
}

actor ConcurrentReplay {
    private var replay = Replay()
    func play(_ video: String) -> Request { replay.play(video) }
    func retry() -> Request { replay.retry() }
    func receive(_ token: Request, purpose: UInt8) -> Bool {
        // No suspension between token validation, policy call and state commit.
        replay.receive(token, purpose: purpose)
    }
    func snapshot() -> Snapshot {
        Snapshot(current: replay.current, calls: replay.policyCalls,
                 decisions: replay.decisions)
    }
}

// Every participant parks before release. No timers, sleeps or scheduler guesses.
actor Gate {
    private let count: Int
    private var parked: [CheckedContinuation<Void, Never>] = []
    private var observer: CheckedContinuation<Void, Never>?
    init(_ count: Int) { self.count = count }
    func enter() async {
        await withCheckedContinuation { continuation in
            parked.append(continuation)
            if parked.count == count { observer?.resume(); observer = nil }
        }
    }
    func ready() async {
        if parked.count == count { return }
        await withCheckedContinuation { observer = $0 }
    }
    func release() {
        precondition(parked.count == count)
        let waiting = parked
        parked.removeAll()
        for continuation in waiting { continuation.resume() }
    }
}

@main struct ConcurrentChecks {
    static func unchanged(_ replay: ConcurrentReplay, _ before: Snapshot) async {
        let after = await replay.snapshot()
        precondition(after == before, "rejected callback mutated state or counters")
    }

    static func duplicates(_ purposes: [UInt8]) async {
        let replay = ConcurrentReplay()
        let token = await replay.play("synthetic-duplicates")
        let gate = Gate(purposes.count)
        let tasks = purposes.map { purpose in
            Task { await gate.enter(); return await replay.receive(token, purpose: purpose) }
        }
        await gate.ready()
        await gate.release()
        var winners: [UInt8] = []
        for (index, task) in tasks.enumerated() {
            if await task.value { winners.append(purposes[index]) }
        }
        let after = await replay.snapshot()
        precondition(winners.count == 1 && after.decisions == 1 && after.calls == 2)
        let expected: UInt8 = winners[0] == 1 ? 0 : 1
        precondition(after.current?.completed == true && after.current?.result == expected)
        for purpose in purposes {
            let accepted = await replay.receive(token, purpose: purpose)
            precondition(!accepted)
        }
        await unchanged(replay, after)
    }

    // Force the transition before two waves of old callbacks: pending and decided.
    static func stale(retry: Bool, sameVideo: Bool) async {
        let replay = ConcurrentReplay()
        let old = await replay.play("synthetic-A")
        let gate = Gate(16)
        let lateGate = Gate(16)
        let tasks = (0..<16).map { index in
            Task { await gate.enter(); return await replay.receive(old, purpose: index % 2 == 0 ? 1 : 2) }
        }
        let lateTasks = (0..<16).map { index in
            Task { await lateGate.enter(); return await replay.receive(old, purpose: index % 2 == 0 ? 1 : 2) }
        }
        await gate.ready()
        await lateGate.ready()
        let current: Request
        if retry { current = await replay.retry() }
        else { current = await replay.play(sameVideo ? "synthetic-A" : "synthetic-B") }
        let pending = await replay.snapshot()
        precondition(pending.current?.completed == false && pending.decisions == 0)
        await gate.release()
        for task in tasks { let accepted = await task.value; precondition(!accepted) }
        await unchanged(replay, pending)
        let accepted = await replay.receive(current, purpose: 2)
        precondition(accepted)
        let decided = await replay.snapshot()
        await lateGate.release()
        for task in lateTasks { let accepted = await task.value; precondition(!accepted) }
        await unchanged(replay, decided)
        precondition(decided.current?.request == current && decided.current?.result == 1 &&
                     decided.decisions == 1 && decided.calls == 3)
    }

    // Old callback and transition race: either serialization is legal. Once the
    // transition returns, old callbacks can never affect the new generation.
    static func transitionRace(retry: Bool) async {
        let replay = ConcurrentReplay()
        let old = await replay.play("synthetic-race")
        let gate = Gate(2)
        let callback = Task { await gate.enter(); return await replay.receive(old, purpose: 1) }
        let transition = Task {
            await gate.enter()
            if retry { return await replay.retry() }
            return await replay.play("synthetic-next")
        }
        await gate.ready()
        await gate.release()
        let won = await callback.value
        let current = await transition.value
        let pending = await replay.snapshot()
        precondition(pending.current?.request == current && pending.current?.completed == false &&
                     pending.current?.result == 3 && pending.decisions == (won ? 1 : 0) &&
                     pending.calls == (won ? 3 : 2))
        let accepted = await replay.receive(current, purpose: 2)
        precondition(accepted)
        let decided = await replay.snapshot()
        let staleAccepted = await replay.receive(old, purpose: 1)
        precondition(!staleAccepted)
        await unchanged(replay, decided)
        precondition(decided.current?.result == 1 && decided.decisions == (won ? 2 : 1) &&
                     decided.calls == (won ? 4 : 3))
    }

    static func pendingRace() async {
        let replay = ConcurrentReplay()
        let token = await replay.play("synthetic-pending")
        let gate = Gate(16)
        let tasks = (0..<16).map { index in
            Task { await gate.enter(); return await replay.receive(token, purpose: index == 0 ? 1 : 0) }
        }
        await gate.ready()
        await gate.release()
        for (index, task) in tasks.enumerated() {
            let accepted = await task.value
            precondition(accepted == (index == 0))
        }
        let after = await replay.snapshot()
        precondition(after.current?.result == 0 && after.current?.completed == true &&
                     after.decisions == 1 && after.calls == 2)
    }

    static func main() async {
        for _ in 0..<64 {
            await duplicates(Array(repeating: 1, count: 16))
            await duplicates((0..<16).map { $0 % 2 == 0 ? 1 : 2 })
            await stale(retry: false, sameVideo: false)
            await stale(retry: false, sameVideo: true)
            await stale(retry: true, sameVideo: true)
            await transitionRace(retry: false)
            await transitionRace(retry: true)
            await pendingRace()
        }
        print("controlled concurrent scenarios=8 rounds=64 passed")
    }
}
