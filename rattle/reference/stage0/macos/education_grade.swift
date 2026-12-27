import Foundation

extension ApprovalDemo {
    // Opt-in, request-scoped fixture input. Missing=0, explicitly suitable=1,
    // unsuitable=0, unknown=2..255. No purpose/reference-label conversion.
    // The existing native three-condition path establishes all three flags first.
    func simulatedPermit(for request: Request, gradeSuitable: UInt8?) -> SimulatedPlaybackPermit? {
        guard let permit = simulatedPermit(for: request),
              approval_grade_permit(1, 1, 1, gradeSuitable ?? 0) == 1 else { return nil }
        return permit
    }
}

#if !GRADE_WEB
@main struct GradeFixtureChecks {
    static func main() {
        var checks = 0
        func check(_ condition: Bool) {
            precondition(condition)
            checks += 1
        }
        for approved: UInt8 in [0, 1] {
            for matches: UInt8 in [0, 1] {
                for allowed: UInt8 in [0, 1] {
                    let legacy = approval_permit(approved, matches, allowed)
                    check(legacy == (approved == 1 && matches == 1 && allowed == 1 ? 1 : 0))
                    for grade: UInt8 in [0, 1] {
                        check(approval_grade_permit(approved, matches, allowed, grade) ==
                              (legacy == 1 && grade == 1 ? 1 : 0))
                    }
                }
            }
        }
        for unknown in UInt8(2)...UInt8.max {
            check(approval_grade_permit(1, 1, 1, unknown) == 0)
            check(approval_grade_permit(unknown, 1, 1, 1) == 0)
            check(approval_grade_permit(1, unknown, 1, 1) == 0)
            check(approval_grade_permit(1, 1, unknown, 1) == 0)
        }
        var demo = ApprovalDemo()
        let absent = Request(session: 0, number: 0, video: "synthetic-absent")
        check(demo.simulatedPermit(for: absent, gradeSuitable: 1) == nil)
        let request = demo.play("synthetic-art-instruction")
        check(demo.simulatedPermit(for: request, gradeSuitable: 1) == nil)
        check(demo.suggest(request, purpose: 1))
        check(demo.simulatedPermit(for: request, gradeSuitable: 1) == nil)
        check(demo.trustedFixtureTeacher(request, decision: .approve))
        check(demo.simulatedPermit(for: request) != nil)
        check(demo.simulatedPermit(for: request, gradeSuitable: nil) == nil)
        check(demo.simulatedPermit(for: request, gradeSuitable: 0) == nil)
        check(demo.simulatedPermit(for: request, gradeSuitable: 1) != nil)
        for unknown in UInt8(2)...UInt8.max {
            check(demo.simulatedPermit(for: request, gradeSuitable: unknown) == nil)
        }
        check(demo.revoke(request))
        check(demo.simulatedPermit(for: request, gradeSuitable: 1) == nil)
        let next = demo.retry()
        check(demo.simulatedPermit(for: request, gradeSuitable: 1) == nil)
        check(demo.simulatedPermit(for: next, gradeSuitable: 1) == nil)
        check(demo.suggest(next, purpose: 2))
        check(demo.trustedFixtureTeacher(next, decision: .approve))
        check(demo.simulatedPermit(for: next) == nil)
        check(demo.simulatedPermit(for: next, gradeSuitable: 1) == nil)
        print("synthetic grade checks=\(checks) passed")
    }
}
#endif
