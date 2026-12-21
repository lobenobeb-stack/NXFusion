import Foundation
import CryptoKit

enum Ports {
    static let ids = ["glow-grid", "tile-drift", "echo-pairs", "circuit-walk", "orbit-shift"]
    struct Profile: Decodable {
        let id, name, category, route, format: String
        let build_id, sha256: String?
        let size: Int?
    }
    struct Feed: Decodable { let profiles: [Profile] }
    static let games: [Profile] = {
        guard let url = Bundle.main.url(forResource: "ports", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let feed = try? JSONDecoder().decode(Feed.self, from: data) else { return [] }
        return feed.profiles.filter { ids.contains($0.id) && $0.route == "shared-source" && $0.format == "nro" }
    }()
    static func match(_ data: Data, build: String, profiles: [Profile]) -> Profile? {
        let digest = Data(SHA256.hash(data: data)).hex
        return profiles.first {
            ids.contains($0.id) && $0.format == "nro" && $0.route == "shared-source" &&
            $0.build_id == build && $0.size == data.count && $0.sha256 == digest
        }
    }

    // Build a single-game bundle from our compiled player. Never copy imported
    // code, provisioning profiles, or the builder's resource signature.
    static func export(_ game: Profile, from source: URL, to output: URL,
                       progress: (Double) -> Void) throws -> Project {
        guard ids.contains(game.id), game.route == "shared-source" else { throw FileIssue.app }
        let fm = FileManager.default
        let app = fm.temporaryDirectory.appendingPathComponent(UUID().uuidString + ".app")
        try fm.createDirectory(at: app, withIntermediateDirectories: false)
        defer { try? fm.removeItem(at: app) }
        let plist = try Data(contentsOf: source.appendingPathComponent("Info.plist"))
        guard var info = try PropertyListSerialization.propertyList(from: plist, format: nil) as? [String:Any],
              info["CFBundleExecutable"] as? String == "NXFusion" else { throw FileIssue.app }
        info["NXFusionLaunchID"] = game.id
        info["CFBundleIdentifier"] = "org.nxfusion.game." + game.id
        info["CFBundleDisplayName"] = game.name
        info["CFBundleName"] = game.name
        let bytes = try PropertyListSerialization.data(fromPropertyList: info, format: .binary, options: 0)
        try bytes.write(to: app.appendingPathComponent("Info.plist"))
        for name in ["NXFusion","NXFusion-LICENSE.txt","Assets.car","ports.json"] {
            try fm.copyItem(at: source.appendingPathComponent(name), to: app.appendingPathComponent(name))
        }
        for file in try fm.contentsOfDirectory(at: source, includingPropertiesForKeys: nil)
            where file.lastPathComponent.hasPrefix("AppIcon") && file.pathExtension == "png" {
            try fm.copyItem(at: file, to: app.appendingPathComponent(file.lastPathComponent))
        }
        var result = try NativePackage.build(app, into: output, progress: progress)
        result.title = game.name
        result.portID = game.id
        result.details = ["NXFusion native port · " + game.id, "Sign the exported IPA before installing it."]
        return result
    }
}
