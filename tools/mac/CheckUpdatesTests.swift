import Foundation

@main
struct CheckUpdatesTests {
  static func main() throws {
    let suite = "BakTuneTest." + UUID().uuidString
    let preferences = UserDefaults(suiteName: suite)!
    defer { preferences.removePersistentDomain(forName: suite) }
    precondition(Language.preferred(preferences, languages: ["ko-KR"]) == "ko")
    precondition(Language.preferred(preferences, languages: ["en-US", "ko"]) == "en")
    precondition(Language.preferred(preferences, languages: ["fr-FR", "ko_KR"]) == "en")
    precondition(Language.preferred(preferences, languages: ["ja-JP"]) == "en")
    preferences.set("ko", forKey: Language.key)
    precondition(Language.preferred(UserDefaults(suiteName: suite)!, languages: ["en"]) == "ko")
    preferences.set("en", forKey: Language.key)
    precondition(Language.preferred(UserDefaults(suiteName: suite)!, languages: ["ko"]) == "en")
    print("PASS OS language fallback and manual overrides")
    let sample = """
      {"tag_name":"v0.10.0","draft":false,"prerelease":false,
       "assets":[{"name":"BakTune-arm64.zip","state":"uploaded","size":50},
                 {"name":"SHA256SUMS","state":"uploaded","size":90}]}
      """
    func status(_ version: String, _ preview: Bool = false, _ json: String? = nil) throws -> UpdateCheck.Status {
      try UpdateCheck.parse(Data((json ?? sample).utf8), installed: version, preview: preview)
    }
    let newer = try status("0.9.9")
    let same = try status("0.10.0")
    let beta = try status("0.10.0", true)
    let older = try status("1.0.0")
    precondition(newer == .available("v0.10.0") && same == .current)
    precondition(beta == newer && older == .current)
    for change in [("false", "true"), ("arm64", "preview"), ("SHA256SUMS", "none"),
                   ("uploaded", "new"), (":50", ":0")] {
      let result = try status("0.1.0", false,
        sample.replacingOccurrences(of: change.0, with: change.1))
      precondition(result == .unavailable)
    }
    for invalid in ["v1", "v2.1.3-beta", "v2.3.4/../../", "v1.-1.0", "v01.2.3"] {
      let result = try? status("0.1.0", false,
        sample.replacingOccurrences(of: "v0.10.0", with: invalid))
      precondition(result == nil)
    }
    let now = Date()
    precondition(!UpdateCheck.due(enabled: false, last: nil, now: now))
    precondition(!UpdateCheck.due(enabled: true, last: now, now: now))
    precondition(UpdateCheck.due(enabled: true, last: now, now: now.addingTimeInterval(604800)))
    print("PASS release checks, opt-in schedule, invalid tags and missing assets")
  }
}
