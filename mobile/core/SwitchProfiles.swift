import Foundation
#if canImport(CryptoKit)
import CryptoKit
#endif

struct SwitchProfile: Decodable, Equatable, Identifiable, Sendable {
    let id, name, version, category, format, core, route: String
    let build_id, sha256, filename: String?
    let size: Int?
    var game: FusionGame? { FusionGame.allCases.first { $0.slug == id } }
}

extension FusionGame {
    var slug: String { title.lowercased().replacingOccurrences(of: " ", with: "-") }
}

struct SwitchProfiles: Decodable, Sendable {
    let schema: Int
    let maintainer, platform: String
    let profiles: [SwitchProfile]
    static let limit = 65536
    static let feed = URL(string: "https://raw.githubusercontent.com/lobenobeb-stack/NXFusion/nxfusion-homebrew-upstream/upstream-games/switch/profiles.json")!

    // Never let the network choose a handler, export path or Bloxicon identity.
    static func read(_ data: Data, baseline: SwitchProfiles? = nil) throws -> SwitchProfiles {
        guard data.count <= limit else { throw FileIssue.profile }
        let list = try JSONDecoder().decode(Self.self, from: data)
        let titles = FusionGame.allCases.map(\.title) + ["Input Monitor", "Display Check", "Bloxicon"]
        guard list.schema == 1, list.maintainer == "NXFusion", list.platform == "Nintendo Switch",
              list.profiles.map(\.name) == titles else { throw FileIssue.profile }
        var digests = Set<String>(), ids = Set<String>()
        for p in list.profiles {
            guard p.id == p.name.lowercased().replacingOccurrences(of: " ", with: "-"),
                  p.core == "nxfusion", p.category == (p.game == nil ? "apps" : "games") else {
                throw FileIssue.profile
            }
            if p.id == "bloxicon" {
                guard p.format == "nsp", p.version == "1.5.1-b12", p.route == "inspect-only",
                      p.filename == "Bloxicon-Switch-1.5.1-b12.nsp",
                      p.build_id == nil, p.sha256 == nil, p.size == nil else { throw FileIssue.profile }
            } else {
                guard p.route == "shared-source", p.format == "nro", p.filename == nil,
                      let size = p.size, (128...4194304).contains(size),
                      let digest = p.sha256, let id = p.build_id,
                      [digest,id].allSatisfy({ $0.count == 64 && $0.utf8.allSatisfy {
                          (48...57).contains($0) || (97...102).contains($0)
                      } && $0.contains(where: { $0 != "0" }) }),
                      digests.insert(digest).inserted, ids.insert(id).inserted,
                      p.version.range(of: #"^[0-9]{1,3}\.[0-9]{1,3}\.[0-9]{1,3}$"#, options: .regularExpression) != nil
                else { throw FileIssue.profile }
            }
        }
        if let baseline {
            for (old,new) in zip(baseline.profiles,list.profiles) {
                if old != new && (old.build_id == new.build_id || old.sha256 == new.sha256 ||
                    baseline.profiles.contains(where: { $0.sha256 == new.sha256 || $0.build_id == new.build_id })) {
                    throw FileIssue.profile
                }
            }
        }
        return list
    }
}

enum FileIssue: LocalizedError {
    case profile, directory, truncated, unsupported
    var errorDescription: String? {
        switch self {
        case .profile: return "Invalid Switch profile data. Existing profiles are unchanged."
        case .directory: return "The package directory is invalid or exceeds the inspection limits."
        case .truncated: return "The file is incomplete. Download it fully and try again."
        case .unsupported: return "Choose a Switch NSO, NRO or PFS0 package (.nsp)."
        }
    }
}

struct Inspection: Identifiable, Sendable {
    let id = UUID()
    let title: String
    let detail: String
    let match: SwitchProfile?
    init(_ title: String, _ detail: String, _ match: SwitchProfile? = nil) {
        self.title = title
        self.detail = detail
        self.match = match
    }
}

private extension Data {
    func u32(_ offset: Int) -> Int {
        Int(withUnsafeBytes { $0.loadUnaligned(fromByteOffset: offset, as: UInt32.self) }.littleEndian)
    }
    func u64(_ offset: Int) -> UInt64 {
        withUnsafeBytes { $0.loadUnaligned(fromByteOffset: offset, as: UInt64.self) }.littleEndian
    }
    var hex: String { map { String(format: "%02x", $0) }.joined() }
}

enum SwitchInspector {
    #if canImport(CryptoKit)
    static func inspect(_ url: URL, profiles: [SwitchProfile]) throws -> Inspection {
        let scoped = url.startAccessingSecurityScopedResource()
        defer { if scoped { url.stopAccessingSecurityScopedResource() } }
        return try scan(url, profiles: profiles) { Data(SHA256.hash(data: $0)).hex }
    }
    #endif

    static func scan(_ url: URL, profiles: [SwitchProfile], digest: (Data) -> String) throws -> Inspection {
        let file = try FileHandle(forReadingFrom: url)
        defer { try? file.close() }
        let size = try file.seekToEnd()
        func read(_ offset: UInt64, _ count: Int) throws -> Data {
            guard offset <= size, UInt64(count) <= size-offset else { throw FileIssue.truncated }
            try file.seek(toOffset: offset)
            guard let data = try file.read(upToCount: count), data.count == count else { throw FileIssue.truncated }
            return data
        }

        let head = try read(0, 32)
        if head.starts(with: "NSO0".utf8) {
            guard size >= 256 else { throw FileIssue.truncated }
            let build = try read(64, 32).hex
            let hint = TitleIndex.bundled?.hint(build) ?? "No unique match in this catalog."
            return Inspection("NSO header", hint + "\n\nBuild ID\n" + build + "\n\nLaunch and export unavailable.")
        }
        if head[16..<20] == Data("NRO0".utf8) && !head.starts(with: "PFS0".utf8) {
            guard head.u32(24) >= 128, UInt64(head.u32(24)) <= size else { throw FileIssue.truncated }
            let build = try read(64,32).hex
            if let p = profiles.first(where: { $0.build_id == build && $0.size == Int(exactly: size) }),
               let length = p.size, length <= 4194304, p.route == "shared-source",
               digest(try read(0,length)) == p.sha256 {
                return Inspection(p.name, "Matched NXFusion \(p.version) by build ID, file size and SHA-256. Open the included mobile edition.", p)
            }
            return Inspection("Unrecognized NRO", "No exact NXFusion profile matches this file. Launch and export are unavailable.\n\nBuild ID\n\(build)")
        }
        guard head.starts(with: "PFS0".utf8) else { throw FileIssue.unsupported }
        let count = head.u32(4), strings = head.u32(8)
        let tableSize = 16 + 24*count, length = tableSize + strings
        guard (1...4096).contains(count), strings > 0, length <= 16*1024*1024, head.u32(12) == 0
        else { throw FileIssue.directory }
        let dir = try read(0,length)
        let payload = size - UInt64(length)
        var spans = [Range<UInt64>](), names = Set<String>()
        var nca = 0, nro = 0, main = ""
        for i in 0..<count {
            let p = 16 + 24*i
            let offset = dir.u64(p), bytes = dir.u64(p+8)
            let start = tableSize + dir.u32(p+16)
            guard start < length, dir.u32(p+20) == 0, offset <= payload, bytes <= payload-offset,
                  let end = dir[start..<min(length,start+1025)].firstIndex(of: 0), end > start,
                  let name = String(data: dir[start..<end], encoding: .utf8)?.lowercased(),
                  !name.contains("/"), !name.contains("\\"), names.insert(name).inserted
            else { throw FileIssue.directory }
            if bytes > 0 { spans.append(offset..<(offset+bytes)) }
            if name.hasSuffix(".nca") { nca += 1 }
            if name.hasSuffix(".nro") { nro += 1 }
            if name == "main", bytes >= 96 {
                let header = try read(UInt64(length)+offset,96)
                if header.starts(with: "NSO0".utf8) {
                    let build = header[64..<96].hex
                    main = "\nMain NSO build ID\n" + build
                    if bytes >= 256, let hint = TitleIndex.bundled?.hint(build) { main += "\n" + hint }
                }
            }
        }
        spans.sort { $0.lowerBound < $1.lowerBound }
        for (a,b) in zip(spans, spans.dropFirst()) where a.overlaps(b) { throw FileIssue.directory }
        let hint = profiles.first { $0.route == "inspect-only" && $0.filename?.lowercased() == url.lastPathComponent.lowercased() }
        let title = hint.map { "\($0.name) · \($0.version)" } ?? "Switch package"
        let info = hint == nil ? "" : "Filename matches the profile. Identity is unverified.\n\n"
        let reason = nca > 0 ? "The package contains NCA archives. This core cannot launch them." : "This package has no verified mobile game handler."
        return Inspection(title, info + reason + " IPA export is unavailable.\n\nPFS0 • \(count) files • \(nca) NCA • \(nro) NRO\n\(size) bytes\(main)\nDirectory SHA-256\n\(digest(dir))")
    }
}

struct TitleIndex: Decodable {
    struct Record: Identifiable, Decodable {
        let id, title, platform, executable: String
        let buildPrefixes: [String: String]
        let issues: [String]
    }
    let schema, revision: Int
    let profiles: [Record]
    static let bundled: TitleIndex? = {
        guard let url = Bundle.main.url(forResource: "compatibility", withExtension: "json"),
              let data = try? Data(contentsOf: url),
              let index = try? JSONDecoder().decode(Self.self, from: data),
              index.schema == 1 else { return nil }
        return index
    }()
    func hint(_ id: String) -> String? {
        guard id.count == 64 else { return nil }
        let matches = profiles.filter { title in
            title.buildPrefixes.values.contains { $0.count == 32 && id.hasPrefix($0) }
        }
        guard matches.count == 1, let entry = matches.first else { return nil }
        return entry.title + " · " + entry.platform + "\nBuild prefix match only. Identity and gameplay are unverified."
    }
}
