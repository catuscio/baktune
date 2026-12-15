import Foundation

enum Language {
  static let key = "BakTuneConnectLanguage"

  static func preferred(_ preferences: UserDefaults, languages: [String] = Locale.preferredLanguages) -> String {
    if let saved = preferences.string(forKey: key), ["ko", "en"].contains(saved) { return saved }
    let code = languages.first?.lowercased().split(whereSeparator: { $0 == "-" || $0 == "_" }).first
    return code == "ko" ? "ko" : "en"
  }
}
