import Foundation

/// Bookmarks are independent of the library's favorites, including for games not yet owned.
enum FusionProfiles {
    enum Platform: String, CaseIterable, Identifiable {
        case all = "All", first = "Switch 1", second = "Switch 2"
        var id: String { rawValue }
        func includes(_ id: String) -> Bool {
            switch self {
            case .all: return true
            case .first: return id.hasPrefix("01")
            case .second: return id.hasPrefix("04")
            }
        }
    }

    static let added = Set(Bundle.main.object(forInfoDictionaryKey: "NXFusionNewProfiles") as? [String] ?? [])
    static let patches = Set(Bundle.main.object(forInfoDictionaryKey: "NXFusionPatchNotes") as? [String] ?? [])

    static func bookmarks(_ raw: String) -> Set<String> {
        Set(raw.split(separator: ",").map(String.init))
    }

    static func toggling(_ id: String, in raw: String) -> String {
        guard id.utf8.count == 16, id.allSatisfy({ $0.isHexDigit }) else { return raw }
        var saved = bookmarks(raw)
        if !saved.insert(id).inserted { saved.remove(id) }
        return saved.sorted().joined(separator: ",")
    }
}
