import Foundation

private extension Data {
    mutating func put<T: FixedWidthInteger>(_ number: T) {
        var value = number.littleEndian
        Swift.withUnsafeBytes(of: &value) { append(contentsOf: $0) }
    }
}

// Write a stored ZIP with bounded reads. Keep the existing native code,
// provisioning data and signatures byte-for-byte. No signing is performed.
enum NativePackage {
    private static let crcTable: [UInt32] = (0..<256).map { value in
        var x = UInt32(value)
        for _ in 0..<8 { x = (x >> 1) ^ (x & 1 == 0 ? 0 : 0xedb88320) }
        return x
    }
    static func regular(_ file: URL) throws -> Bool {
        let values = try file.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .isDirectoryKey])
        guard values.isSymbolicLink != true else { throw FileIssue.invalidPath }
        if values.isDirectory == true { return false }
        guard values.isRegularFile == true else { throw FileIssue.invalidPath }
        return true
    }
    static func app(in folder: URL) throws -> URL {
        guard try !regular(folder) else { throw FileIssue.app }
        if folder.pathExtension.lowercased() == "app" { return folder }
        var root = folder
        if folder.pathExtension.lowercased() == "xcarchive" {
            for part in ["Products", "Applications"] {
                root = root.appendingPathComponent(part)
                guard try !regular(root) else { throw FileIssue.app }
            }
        }
        let apps = try FileManager.default.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)
            .filter { $0.pathExtension.lowercased() == "app" }
        guard apps.count == 1, let item = apps.first, try !regular(item) else { throw FileIssue.app }
        return item
    }
    private static func metadata(_ app: URL) throws -> (String,String) {
        let plist = app.appendingPathComponent("Info.plist")
        guard try regular(plist), let size = try plist.resourceValues(forKeys: [.fileSizeKey]).fileSize,
              size <= 1048576,
              let info = try PropertyListSerialization.propertyList(from: Data(contentsOf: plist),
                    options: [], format: nil) as? [String: Any],
              info["CFBundlePackageType"] as? String == "APPL",
              let id = info["CFBundleIdentifier"] as? String,
              id.range(of: #"^[A-Za-z0-9][A-Za-z0-9.-]{0,254}$"#, options: .regularExpression) != nil,
              let executable = info["CFBundleExecutable"] as? String,
              !["", ".", ".."].contains(executable), !executable.contains("/"),
              !executable.contains("\\"), !executable.contains("\0") else { throw FileIssue.app }
        let binary = app.appendingPathComponent(executable)
        guard try regular(binary) else { throw FileIssue.app }
        let file = try FileHandle(forReadingFrom: binary)
        defer { try? file.close() }
        guard let header = try file.read(upToCount: 32), header.count == 32,
              header.u32(0) == 0xfeedfacf, header.u32(4) == 0x0100000c, header.u32(12) == 2,
              (1...4096).contains(header.u32(16)), (8...1048576).contains(header.u32(20)),
              let commands = try file.read(upToCount: header.u32(20)), commands.count == header.u32(20)
        else { throw FileIssue.app }
        var cursor = 0, device = false, text = false, entry = false
        let length = try file.seekToEnd()
        for _ in 0..<header.u32(16) {
            guard cursor+8 <= commands.count else { throw FileIssue.app }
            let cmd = commands.u32(cursor), bytes = commands.u32(cursor+4)
            guard bytes >= 8, bytes % 8 == 0, bytes <= commands.count-cursor else { throw FileIssue.app }
            if cmd == 0x32 {
                guard bytes >= 24, commands.u32(cursor+8) == 2 else { throw FileIssue.app }
                device = true
            }
            if cmd == 0x25 && bytes >= 16 { device = true }
            if cmd == 0x80000028 && bytes >= 24 && commands.u64(cursor+8) < length { entry = true }
            if cmd == 0x19 && bytes >= 72 {
                let start = commands.u64(cursor+40), count = commands.u64(cursor+48)
                guard start <= length, count <= length-start else { throw FileIssue.app }
                if commands.u32(cursor+60) & 4 != 0 && count > 0 { text = true }
            }
            cursor += bytes
        }
        guard cursor == commands.count, device, text, entry else { throw FileIssue.app }
        return (id,executable)
    }
    static func build(_ folder: URL, into output: URL,
                      progress: (Double) -> Void = { _ in }) throws -> Project {
        let source = try app(in: folder)
        let (id, executable) = try metadata(source)
        let fm = FileManager.default
        var files = [(url: URL, path: Data, size: Int, mode: UInt32)]()
        var total = 0, names = Set<String>(), nodes = 0
        func walk(_ root: URL, _ prefix: String, _ depth: Int) throws {
            guard depth < 48 else { throw FileIssue.limit }
            for url in try fm.contentsOfDirectory(at: root, includingPropertiesForKeys: nil)
                .sorted(by: { $0.lastPathComponent < $1.lastPathComponent }) {
                try Task.checkCancellation()
                nodes += 1
                let path = prefix + url.lastPathComponent
                guard nodes < 32000, path.utf8.count <= 1024, !path.contains("\\"),
                      !path.unicodeScalars.contains(where: { $0.value < 32 }),
                      names.insert(path.lowercased()).inserted else { throw FileIssue.invalidPath }
                if try !regular(url) { try walk(url,path+"/",depth+1); continue }
                let attrs = try fm.attributesOfItem(atPath: url.path)
                guard let size = attrs[.size] as? Int, size >= 0, size < Int(UInt32.max) else { throw FileIssue.limit }
                let isExec = ((attrs[.posixPermissions] as? Int ?? 0) & 0o111) != 0 || (depth == 0 && url.lastPathComponent == executable)
                files.append((url,Data(path.utf8),size,isExec ? 0o100755 : 0o100644))
                total += size
                guard total < Int(UInt32.max) else { throw FileIssue.limit }
            }
        }
        try walk(source, "Payload/"+source.lastPathComponent+"/", 0)
        let expected = files.reduce(total + 22) { $0 + 92 + 2*$1.path.count }
        guard expected < Int(UInt32.max) else { throw FileIssue.limit }
        try Data().write(to: output, options: .withoutOverwriting)
        var finished = false
        defer { if !finished { try? fm.removeItem(at: output) } }
        let out = try FileHandle(forWritingTo: output)
        defer { try? out.close() }
        var offset = 0, central = Data(), lastPercent = -1
        func emit(_ bytes: Data) throws {
            try out.write(contentsOf: bytes)
            offset += bytes.count
        }
        for file in files {
            try Task.checkCancellation()
            let start = UInt32(offset)
            var header = Data()
            for n: UInt16 in [20, 0x0808, 0, 0, 33] { header.put(n) }
            var local = Data()
            local.put(UInt32(0x04034b50))
            local.append(header)
            local.append(Data(count: 12))
            local.put(UInt16(file.path.count))
            local.put(UInt16(0))
            local.append(file.path)
            try emit(local)
            var crc = UInt32.max, written = 0
            let input = try FileHandle(forReadingFrom: file.url)
            defer { try? input.close() }
            while let chunk = try input.read(upToCount: 256*1024), !chunk.isEmpty {
                try Task.checkCancellation()
                written += chunk.count
                guard written <= file.size else { throw FileIssue.app }
                chunk.withUnsafeBytes { bytes in
                    for b in bytes.bindMemory(to: UInt8.self) {
                        crc = (crc >> 8) ^ crcTable[Int((crc ^ UInt32(b)) & 255)]
                    }
                }
                try emit(chunk)
                let percent = offset * 100 / expected
                if percent != lastPercent { lastPercent = percent; progress(Double(percent)/100) }
            }
            guard written == file.size else { throw FileIssue.truncated }
            var trailer = Data()
            trailer.put(UInt32(0x08074b50))
            trailer.put(~crc)
            trailer.put(UInt32(written))
            trailer.put(UInt32(written))
            try emit(trailer)
            central.put(UInt32(0x02014b50))
            central.put(UInt16(0x0314))
            central.append(header)
            central.append(trailer.dropFirst(4))
            central.put(UInt16(file.path.count))
            central.append(Data(count: 8))
            central.put(file.mode << 16)
            central.put(start)
            central.append(file.path)
        }
        var end = Data()
        end.put(UInt32(0x06054b50))
        end.put(UInt32(0))
        end.put(UInt16(files.count))
        end.put(UInt16(files.count))
        end.put(UInt32(central.count))
        end.put(UInt32(offset))
        end.put(UInt16(0))
        try emit(central)
        try emit(end)
        guard offset == expected else { throw FileIssue.app }
        try out.close()
        finished = true
        progress(1)
        var project = Project(name: source.lastPathComponent, format: "iOS", size: UInt64(offset))
        project.artifact = output.lastPathComponent
        project.details = [id, "ARM64 · iPhoneOS · \(files.count) files",
            "Existing native bundle packaged as an IPA. Signing and device eligibility have not been verified."]
        return project
    }
}
