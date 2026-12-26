// The C importer supplies the function's C calling convention and UInt8 types.
// All decisions are made by the linked Rattle export, in this process.
let cases: [(String, UInt8, UInt8, UInt8)] = [
    ("educational-allow", 7, 1, 0),
    ("noneducational-deny", 7, 2, 1),
    ("other-app-preserve", 9, 1, 2),
    ("pending-classification", 7, 0, 3),
    ("unsupported-purpose", 7, 255, 4),
    ("other-app-pending-preserve", 9, 0, 2),
]

for (name, app, purpose, expected) in cases {
    let actual = education(app, purpose)
    precondition(actual == expected, "\(name): expected \(expected), got \(actual)")
    print("\(name) app=\(app) purpose=\(purpose) result=\(actual)")
}
print("same-process cases=\(cases.count) passed")
