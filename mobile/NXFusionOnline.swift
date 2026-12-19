import Foundation
import CryptoKit
import Security

/// A fresh certificate pin and an independent bearer secret are exchanged out of band.
private final class StudioTrust: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    let fingerprint: Data
    init(_ fingerprint: Data) { self.fingerprint = fingerprint }

    func urlSession(_ session: URLSession, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        guard challenge.protectionSpace.authenticationMethod == NSURLAuthenticationMethodServerTrust,
              let trust = challenge.protectionSpace.serverTrust,
              let chain = SecTrustCopyCertificateChain(trust) as? [SecCertificate],
              let leaf = chain.first,
              Data(SHA256.hash(data: SecCertificateCopyData(leaf) as Data)) == fingerprint,
              SecTrustSetAnchorCertificates(trust, [leaf] as CFArray) == errSecSuccess,
              SecTrustSetAnchorCertificatesOnly(trust, true) == errSecSuccess,
              SecTrustEvaluateWithError(trust, nil)
        else { completionHandler(.cancelAuthenticationChallenge, nil); return }
        completionHandler(.useCredential, URLCredential(trust: trust))
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, didReceive challenge: URLAuthenticationChallenge,
                    completionHandler: @escaping (URLSession.AuthChallengeDisposition, URLCredential?) -> Void) {
        urlSession(session, didReceive: challenge, completionHandler: completionHandler)
    }

    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

private final class CatalogTransport: NSObject, URLSessionTaskDelegate, @unchecked Sendable {
    func urlSession(_ session: URLSession, task: URLSessionTask, willPerformHTTPRedirection response: HTTPURLResponse,
                    newRequest request: URLRequest, completionHandler: @escaping (URLRequest?) -> Void) {
        completionHandler(nil)
    }
}

enum NXFusionOnline {
    struct Job: Decodable {
        let state: String
        let platform: String
    }
    struct Release: Decodable { let tag_name: String; let draft: Bool }

    private static func read(_ request: URLRequest, limit: Int, trust: URLSessionTaskDelegate? = nil) async throws -> Data {
        let config = URLSessionConfiguration.ephemeral
        config.urlCredentialStorage = nil
        config.httpCookieStorage = nil
        config.urlCache = nil
        config.timeoutIntervalForRequest = 10
        config.timeoutIntervalForResource = 20
        let session = URLSession(configuration: config, delegate: trust, delegateQueue: nil)
        defer { session.invalidateAndCancel() }
        let (stream, response) = try await session.bytes(for: request, delegate: trust)
        if (response as? HTTPURLResponse)?.statusCode == 404 { throw URLError(.fileDoesNotExist) }
        guard let http = response as? HTTPURLResponse, http.url == request.url,
              [200, 202].contains(http.statusCode), http.expectedContentLength <= Int64(limit)
        else { throw URLError(.badServerResponse) }
        var data = Data()
        for try await byte in stream {
            guard data.count < limit else { throw URLError(.dataLengthExceedsMaximum) }
            data.append(byte)
        }
        return data
    }

    /// Prefer the released registry. Until it lands, the NXFusion catalog branch is the source.
    static func catalog(limit: Int) async throws -> Data {
        for branch in ["main", "nxfusion-homebrew-upstream"] {
            let url = URL(string: "https://raw.githubusercontent.com/lobenobeb-stack/NXFusion/\(branch)/upstream-games/catalog.json")!
            do {
                return try await read(URLRequest(url: url), limit: limit, trust: CatalogTransport())
            } catch let error as URLError where error.code == .fileDoesNotExist { continue }
        }
        throw URLError(.fileDoesNotExist)
    }

    static func contact(_ code: String, build: Bool) async throws -> Job {
        let parts = code.split(whereSeparator: { $0.isWhitespace }).map(String.init)
        guard parts.count == 3, let pin = Data(base64Encoded: parts[1]), pin.count == 32,
              parts[2].range(of: #"^[A-Za-z0-9_-]{32}$"#, options: .regularExpression) != nil
        else { throw URLError(.badURL) }
        let address = parts[0].split(separator: ":", omittingEmptySubsequences: false)
        let octets = address[0].split(separator: ".", omittingEmptySubsequences: false)
        let ip = octets.compactMap { UInt8($0) }
        guard address.count == 2, let port = UInt16(address[1]), port > 0,
              ip.count == 4, ip.map({ String($0) }).joined(separator: ".") == address[0],
              ip[0] == 10 || (ip[0] == 172 && (16...31).contains(ip[1])) ||
              (ip[0] == 192 && ip[1] == 168) || (ip[0] == 169 && ip[1] == 254) ||
              ip == [127, 0, 0, 1],
              let url = URL(string: "https://\(parts[0])/v1/" + (build ? "build" : "status"))
        else { throw URLError(.badURL) }
        var req = URLRequest(url: url)
        req.httpMethod = build ? "POST" : "GET"
        req.setValue("Bearer " + parts[2], forHTTPHeaderField: "Authorization")
        let data = try await read(req, limit: 1024, trust: StudioTrust(pin))
        let job = try JSONDecoder().decode(Job.self, from: data)
        guard ["Windows", "macOS", "Linux"].contains(job.platform),
              ["idle", "working", "declined", "awaiting", "failed", "complete"].contains(job.state)
        else { throw URLError(.cannotParseResponse) }
        return job
    }

    static func profile(_ title: String, in table: String) throws -> String {
        let id = title.trimmingCharacters(in: .whitespacesAndNewlines).uppercased()
        guard id.isEmpty || id.range(of: #"^(0100|0400)[0-9A-F]{12}$"#, options: .regularExpression) != nil
        else { throw URLError(.badURL) }
        var versions = [String: String]()
        for line in table.split(separator: "\n") where line.hasPrefix("| [") {
            let cells = line.split(separator: "|", omittingEmptySubsequences: false)
            guard cells.count >= 5 else { continue }
            let key = cells[2].trimmingCharacters(in: CharacterSet(charactersIn: " " + String(UnicodeScalar(96))))
            guard key.range(of: #"^(0100|0400)[0-9A-F]{12}$"#, options: .regularExpression) != nil,
                  cells[1].contains("](\(key)/README.md") else { continue }
            versions[key] = String(cells[3].trimmingCharacters(in: .whitespaces).prefix(80))
        }
        guard !versions.isEmpty else { throw URLError(.cannotParseResponse) }
        if id.isEmpty { return "\(versions.count) titles in the public NXNative version table." }
        return versions[id].map { "\(id) · \($0)" } ?? "\(id) is absent from the public table."
    }

    static func check(_ title: String) async -> String {
        var result = [String]()
        do {
            let url = URL(string: "https://raw.githubusercontent.com/seedds/nxnative/main/dm/games/README.md")!
            let data = try await read(URLRequest(url: url), limit: 1_048_576)
            result.append(try profile(title, in: String(decoding: data, as: UTF8.self)))
        } catch { result.append("Check the title ID and connection. Profile lookup unavailable.") }
        do {
            let url = URL(string: "https://api.github.com/repos/lobenobeb-stack/NXFusion/releases?per_page=5")!
            var req = URLRequest(url: url)
            req.setValue("NXFusion-Mobile", forHTTPHeaderField: "User-Agent")
            let data = try await read(req, limit: 1_048_576)
            let releases = try JSONDecoder().decode([Release].self, from: data)
            if let release = releases.first(where: { !$0.draft }) {
                result.append("Latest public NXFusion tag · " + release.tag_name.prefix(64))
            } else { result.append("No public release found.") }
        } catch { result.append("Release feed unavailable.") }
        return result.joined(separator: "\n")
    }
}
