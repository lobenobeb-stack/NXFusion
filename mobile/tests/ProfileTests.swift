import Foundation

@main struct ProfileTests {
    static func main() throws {
        let data = try Data(contentsOf: URL(fileURLWithPath: CommandLine.arguments[1]))
        let base = try SwitchProfiles.read(data)
        let update = try SwitchProfiles.read(data, baseline: base)
        precondition(base.profiles == update.profiles && base.profiles.count == 8)
        let json = String(decoding: data, as: UTF8.self)
        for (key,to) in [("inspect-only","shared-source"),("nxfusion","other"),
                         ("glow-grid","unknown"),("1.5.1-b12","1.5.1-b13"),
                         (String(base.profiles[0].size!),"4294967295"),("games","apps")] {
            let changed = json.replacingOccurrences(of: key, with: to)
            precondition(changed != json && (try? SwitchProfiles.read(Data(changed.utf8), baseline: base)) == nil)
        }
        let folder = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
        try FileManager.default.createDirectory(at: folder, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: folder) }
        let url = folder.appendingPathComponent("Bloxicon-Switch-1.5.1-b12.nsp")
        func check(_ bytes: Data, fileSize: UInt64? = nil) throws -> Inspection {
            try bytes.write(to: url)
            if let fileSize {
                let handle = try FileHandle(forWritingTo: url)
                try handle.truncate(atOffset: fileSize)
                try handle.close()
            }
            return try SwitchInspector.scan(url, profiles: base.profiles) { "directory \($0.count)" }
        }
        func write(_ value: UInt32, to data: inout Data, at offset: Int) {
            withUnsafeBytes(of: value.littleEndian) { data.replaceSubrange(offset..<offset+4, with: $0) }
        }
        var pfs = Data("PFS0".utf8) + Data(count: 36) + Data("app.nca\0".utf8)
        write(1, to: &pfs, at: 4)
        write(8, to: &pfs, at: 8)
        write(40*1024*1024, to: &pfs, at: 24)
        let result = try check(pfs, fileSize: UInt64(40*1024*1024 + pfs.count))
        precondition(result.match == nil && result.title.contains("Bloxicon") &&
                     result.detail.contains("1 NCA") && result.detail.contains("directory 48"))
        precondition((try? check(pfs)) == nil)
        var nso = pfs
        write(96, to: &nso, at: 24)
        nso.replaceSubrange(40..<48,with: Data("main\0\0\0\0".utf8))
        nso += Data("NSO0".utf8) + Data(count: 92)
        let info = try check(nso)
        precondition(info.match == nil && info.detail.contains("Main NSO build ID"))
        for (offset,value) in [(0,0),(4,4097),(8,16777216),(12,1),(20,1),(28,1),(32,9),(36,1)] {
            var bad = nso
            write(UInt32(value),to: &bad,at: offset)
            precondition((try? check(bad)) == nil)
        }
        for n in 0..<nso.count { precondition((try? check(nso.prefix(n))) == nil) }
        if CommandLine.arguments.count > 2 {
            for profile in base.profiles where profile.format == "nro" {
                let file = URL(fileURLWithPath: CommandLine.arguments[2]).appendingPathComponent(profile.id+".nro")
                #if canImport(CryptoKit)
                let good = try SwitchInspector.inspect(file, profiles: base.profiles)
                #else
                let source = try Data(contentsOf: file)
                let good = try SwitchInspector.scan(file, profiles: base.profiles) { bytes in
                    precondition(source == bytes)
                    return profile.sha256!
                }
                #endif
                let bad = try SwitchInspector.scan(file, profiles: base.profiles) { _ in "mismatch" }
                precondition(good.match == profile && bad.match == nil)
            }
        }
        print("Switch profile validation, large NSP, file bounds and routing passed")
    }
}
