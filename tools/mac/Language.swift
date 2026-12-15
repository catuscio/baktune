import Foundation

enum Language {
  static let key = "BakTuneConnectLanguage"

  static func preferred(_ preferences: UserDefaults, languages: [String] = Locale.preferredLanguages) -> String {
    if let saved = preferences.string(forKey: key), ["ko", "en"].contains(saved) { return saved }
    for language in languages {
      if let code = language.lowercased().split(whereSeparator: { $0 == "-" || $0 == "_" }).first,
        code == "en" || code == "ko" { return String(code) }
    }
    return "en"
  }
}
