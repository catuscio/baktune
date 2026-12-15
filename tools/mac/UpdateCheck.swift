import Foundation

enum UpdateCheck {
  enum Status: Equatable {
    case available(String), current, unavailable
  }

  private struct Release: Decodable {
    struct Asset: Decodable {
      let name: String
      let state: String
      let size: Int
    }
    let tag_name: String
    let draft: Bool
    let prerelease: Bool
    let assets: [Asset]
  }

  static let endpoint = URL(string: "https://api.github.com/repos/catuscio/baktune/releases/latest")!
  static let releases = URL(string: "https://github.com/catuscio/baktune/releases/latest")!
  static let interval: TimeInterval = 7 * 24 * 60 * 60

  static func due(enabled: Bool, last: Date?, now: Date) -> Bool {
    enabled && (last.map { now.timeIntervalSince($0) >= interval || now < $0 } ?? true)
  }

  static func parse(_ data: Data, installed: String, preview: Bool) throws -> Status {
    func version(_ value: String) throws -> [Int] {
      let numbers = value.split(separator: ".", omittingEmptySubsequences: false).compactMap { Int($0) }
      guard numbers.count == 3, numbers.allSatisfy({ $0 >= 0 }),
        numbers.map(String.init).joined(separator: ".") == value
      else { throw URLError(.cannotParseResponse) }
      return numbers
    }
    let release = try JSONDecoder().decode(Release.self, from: data)
    guard !release.draft, !release.prerelease, release.tag_name.first == "v",
      ["BakTune-arm64.zip", "SHA256SUMS"].allSatisfy({ name in
        release.assets.contains { $0.name == name && $0.state == "uploaded" && $0.size > 0 }
      }) else { return .unavailable }
    let remote = try version(String(release.tag_name.dropFirst()))
    let local = try version(installed)
    return local.lexicographicallyPrecedes(remote) || (preview && remote == local)
      ? .available(release.tag_name) : .current
  }

  static func fetch() async throws -> Status {
    let config = URLSessionConfiguration.ephemeral
    config.httpCookieStorage = nil
    config.urlCredentialStorage = nil
    config.timeoutIntervalForResource = 12
    let session = URLSession(configuration: config)
    defer { session.invalidateAndCancel() }
    var request = URLRequest(url: endpoint)
    request.setValue("BakTune-Connect", forHTTPHeaderField: "User-Agent")
    request.setValue("application/vnd.github+json", forHTTPHeaderField: "Accept")
    let (bytes, response) = try await session.bytes(for: request)
    guard let http = response as? HTTPURLResponse, http.url == endpoint else {
      throw URLError(.badServerResponse)
    }
    if http.statusCode == 404 { return .unavailable }
    guard http.statusCode == 200,
      let installed = Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String
    else { throw URLError(.badServerResponse) }
    var data = Data()
    for try await byte in bytes {
      guard data.count < 512 * 1024 else { throw URLError(.dataLengthExceedsMaximum) }
      data.append(byte)
    }
    return try parse(data, installed: installed,
      preview: Bundle.main.infoDictionary?["BakTunePreview"] as? Bool == true)
  }
}
