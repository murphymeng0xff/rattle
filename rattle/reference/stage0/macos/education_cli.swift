import Foundation

struct Video: Codable, Equatable {
    let title: String
    let description: String
}

enum CLIError: Error { case invalid(String) }

struct Classification {
    let purpose: UInt8
    let evidence: String?
}

// Replace this interface to integrate a classifier; policy stays in Rattle.
protocol TextClassifier {
    var name: String { get }
    func classify(_ video: Video) throws -> Classification
}

struct OfflineSyntheticRules: TextClassifier {
    let name = "offline-synthetic-exact-rules-v1"
    func classify(_ video: Video) throws -> Classification {
        // Intentionally tiny exact-match fixtures, not a general semantic model.
        if video == Video(title: "Synthetic algebra lesson",
                          description: "Worked example: solve 2x + 3 = 7.") {
            return Classification(purpose: 1, evidence: "exact synthetic algebra fixture")
        }
        if video == Video(title: "Synthetic dance clip",
                          description: "Entertainment-only dance montage.") {
            return Classification(purpose: 2, evidence: "exact synthetic entertainment fixture")
        }
        return Classification(purpose: 0, evidence: nil)
    }
}

struct ExternalResult: Codable {
    let title: String
    let description: String
    let purpose: String
    let evidence: String?
}

struct ExternalClassifier: TextClassifier {
    let name = "external-json-unverified-assertion"
    let path: String
    func classify(_ video: Video) throws -> Classification {
        let data = try Data(contentsOf: URL(fileURLWithPath: path))
        let result = try JSONDecoder().decode(ExternalResult.self, from: data)
        guard result.title == video.title, result.description == video.description else {
            throw CLIError.invalid("external result title/description mismatch")
        }
        let purpose: UInt8
        switch result.purpose {
        case "educational": purpose = 1
        case "noneducational": purpose = 2
        case "pending": purpose = 0
        default: throw CLIError.invalid("unsupported external purpose")
        }
        let evidence = result.evidence?.trimmingCharacters(in: .whitespacesAndNewlines)
        // A supplied label alone is insufficient. Evidence is caller asserted,
        // not independently verified or a claim that classification is correct.
        guard let evidence, !evidence.isEmpty, purpose != 0 else {
            return Classification(purpose: 0, evidence: nil)
        }
        return Classification(purpose: purpose, evidence: evidence)
    }
}

func evaluate(_ video: Video, classifier: any TextClassifier) throws -> [String: Any] {
    guard !video.title.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty else {
        throw CLIError.invalid("title must not be empty")
    }
    var replay = Replay()
    let request = replay.play(video.title) // Existing Rattle pending call.
    let start = DispatchTime.now().uptimeNanoseconds
    let classification = try classifier.classify(video)
    let elapsed = Double(DispatchTime.now().uptimeNanoseconds - start) / 1_000_000
    if classification.purpose != 0 {
        guard replay.receive(request, purpose: classification.purpose) else {
            throw CLIError.invalid("classification rejected by existing replay validation")
        }
    }
    guard let result = replay.current?.result else { throw CLIError.invalid("missing playback") }
    let decision: String
    switch result {
    case 0: decision = "allow"
    case 1: decision = "deny"
    case 3: decision = "pending"
    default: throw CLIError.invalid("unexpected native policy result: \(result)")
    }
    return ["decision": decision, "policy_result": Int(result),
            "policy": "native-rattle-education", "policy_calls": replay.policyCalls,
            "classifier": classifier.name, "classification_latency_ms": elapsed,
            "latency_scope": "local classify call; external includes file read/decode, not upstream inference",
            "purpose": Int(classification.purpose), "evidence": classification.evidence as Any? ?? NSNull(),
            "input_tokens": NSNull(), "output_tokens": NSNull()]
}

#if !APPROVAL_DEMO
@main struct EducationCLI {
    static func main() {
        do {
            let args = Array(CommandLine.arguments.dropFirst())
            if args == ["--self-test"] {
                let fixtures: [(Video, String)] = [
                    (Video(title: "Synthetic algebra lesson", description: "Worked example: solve 2x + 3 = 7."), "allow"),
                    (Video(title: "Synthetic dance clip", description: "Entertainment-only dance montage."), "deny"),
                    (Video(title: "Synthetic unknown", description: "No evidence."), "pending")]
                for (video, expected) in fixtures {
                    let output = try evaluate(video, classifier: OfflineSyntheticRules())
                    guard output["decision"] as? String == expected else {
                        throw CLIError.invalid("self-test failed: \(expected)")
                    }
                }
                print("text CLI synthetic checks=3 passed")
                return
            }
            if args == ["--help"] {
                print("usage: education-swift --title TEXT --description TEXT [--classification FILE.json]")
                return
            }
            var values: [String: String] = [:]
            var index = 0
            while index < args.count {
                let key = args[index]
                guard ["--title", "--description", "--classification"].contains(key),
                      index + 1 < args.count, values[key] == nil else {
                    throw CLIError.invalid("unknown, duplicate or incomplete option: \(key)")
                }
                values[key] = args[index + 1]
                index += 2
            }
            guard let title = values["--title"], let description = values["--description"] else {
                throw CLIError.invalid("required: --title TEXT --description TEXT; see --help")
            }
            let classifier: any TextClassifier = values["--classification"].map { ExternalClassifier(path: $0) } ?? OfflineSyntheticRules()
            let output = try evaluate(Video(title: title, description: description), classifier: classifier)
            let data = try JSONSerialization.data(withJSONObject: output, options: [.sortedKeys])
            print(String(decoding: data, as: UTF8.self))
        } catch {
            let data = try! JSONSerialization.data(withJSONObject: ["error": String(describing: error)])
            FileHandle.standardError.write(data + Data([10]))
            exit(2) // Input/technical errors are distinct from all successful decisions.
        }
    }
}
#endif
