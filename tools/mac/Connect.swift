import Cocoa
import WebKit

// The picker inspects names and file metadata only. After consent, the staged
// player checks the same directory and WAV headers before applying any settings.
private struct SongFolder: Sendable {
  enum Problem: String, Error {
    case scope, empty, invalid, unreadable
  }

  let url: URL
  let count: Int
  let identity: String

  static func inspect(_ selection: URL, home: URL) throws -> SongFolder {
    let files = FileManager.default
    let folder = selection.resolvingSymlinksInPath().standardizedFileURL
    let support = home.resolvingSymlinksInPath()
      .appendingPathComponent("Library/Application Support/BakTune").pathComponents
    let packages = ["app", "logicx", "baktune"]
    let keys: Set<URLResourceKey> = [.isDirectoryKey, .isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]
    let info = try selection.resourceValues(forKeys: keys)
    guard info.isDirectory == true, info.isSymbolicLink != true,
      !support.starts(with: folder.pathComponents), !folder.pathComponents.starts(with: support),
      !packages.contains(folder.pathExtension.lowercased())
    else { throw Problem.scope }
    let attributes = try files.attributesOfItem(atPath: folder.path)
    guard let device = attributes[.systemNumber] as? NSNumber,
      let inode = attributes[.systemFileNumber] as? NSNumber
    else { throw Problem.unreadable }
    var failed = false
    guard let items = files.enumerator(at: folder, includingPropertiesForKeys: Array(keys),
      errorHandler: { _, _ in failed = true; return false })
    else { throw Problem.unreadable }
    var count = 0
    var hasData = false
    for case let item as URL in items {
      try Task.checkCancellation()
      let properties = try item.resourceValues(forKeys: keys)
      let ext = item.pathExtension.lowercased()
      if item.lastPathComponent.hasPrefix(".") || properties.isSymbolicLink == true
        || (properties.isDirectory == true && packages.contains(ext)) {
        if properties.isDirectory == true { items.skipDescendants() }
        continue
      }
      if ext == "wav", properties.isRegularFile == true {
        count += 1
        if (properties.fileSize ?? 0) > 0 { hasData = true }
      }
    }
    guard !failed else { throw Problem.unreadable }
    guard count > 0 else { throw Problem.empty }
    guard hasData else { throw Problem.invalid }
    return SongFolder(url: folder, count: count, identity: "\(device):\(inode)")
  }
}

@main
@MainActor
final class Connect: NSObject, NSApplicationDelegate, WKScriptMessageHandlerWithReply,
  WKNavigationDelegate
{
  let root = Bundle.main.resourceURL!
  let home =
    ProcessInfo.processInfo.environment["HOME"]
    ?? FileManager.default.homeDirectoryForCurrentUser.path
  let probe = CommandLine.arguments.contains("--probe-only")
  var window: NSWindow!
  var browser: WKWebView!
  var cancel: URL?
  private var scan: Task<SongFolder, Error>?
  private var activated: String?
  private var triedProbeFolder = false
  var working = false
  var checking = false
  private let preferences = UserDefaults.standard
  private lazy var language = probe
    ? (CommandLine.arguments.contains("--english") ? "en" : "ko")
    : Language.preferred(preferences)
  private let weekly = "BakTuneWeeklyChecks"
  private let checked = "BakTuneLastCheck"

  private func title(_ ko: String, _ en: String) -> String {
    language == "ko" ? ko : en
  }

  @objc private func automaticChecks(_ sender: NSMenuItem) {
    let enabled = sender.state != .on
    sender.state = enabled ? .on : .off
    preferences.set(enabled, forKey: weekly)
    if enabled { check(manual: true) }
  }

  @objc private func checkNow() { check(manual: true) }

  private func check(manual: Bool) {
    guard !probe, !checking, !working else { return }
    checking = true
    preferences.set(Date(), forKey: checked)
    Task {
      defer { checking = false }
      let result = try? await UpdateCheck.fetch()
      guard !working, manual || preferences.bool(forKey: weekly) else { return }
      let alert = NSAlert()
      switch result {
      case .available(let tag):
        alert.messageText = title("박튠 \(tag)을 사용할 수 있어요", "BakTune \(tag) is available")
        alert.informativeText = title("GitHub에서 박튠을 받고 새 버전에서 업데이트를 선택하세요.",
          "Download BakTune from GitHub and choose Update in the new version.")
        alert.addButton(withTitle: title("나중에", "Later"))
        alert.addButton(withTitle: title("배포 페이지 열기", "Open release page"))
        if alert.runModal() == .alertSecondButtonReturn { NSWorkspace.shared.open(UpdateCheck.releases) }
        return
      case .current:
        alert.messageText = title("현재 버전이 최신이에요.", "You're up to date.")
      case .unavailable:
        alert.messageText = title("아직 설치할 정식 버전이 없어요.", "No stable Mac package is available yet.")
      case nil:
        alert.messageText = title("업데이트를 확인하지 못했어요. 나중에 다시 시도하세요.",
          "Could not check for updates. Try again later.")
      }
      if manual { alert.runModal() }
    }
  }

  static func main() {
    let app = NSApplication.shared
    let delegate = Connect()
    app.delegate = delegate
    withExtendedLifetime(delegate) { app.run() }
  }

  func applicationDidFinishLaunching(_ notification: Notification) {
    let config = WKWebViewConfiguration()
    config.websiteDataStore = .nonPersistent()
    config.userContentController.addUserScript(WKUserScript(
      source: "window.bakLanguage='\(language)'", injectionTime: .atDocumentStart, forMainFrameOnly: true))
    config.userContentController.addScriptMessageHandler(self, contentWorld: .page, name: "setup")
    let frame = NSRect(x: 0, y: 0, width: probe ? 820 : 920, height: probe ? 620 : 650)
    window = NSWindow(
      contentRect: frame, styleMask: [.titled, .closable, .resizable, .miniaturizable],
      backing: .buffered, defer: false)
    window.title = "BakTune"
    window.contentMinSize = NSSize(width: 820, height: 620)
    window.isReleasedWhenClosed = false
    browser = WKWebView(frame: frame, configuration: config)
    browser.navigationDelegate = self
    window.contentView = browser
    window.center()
    let menu = NSMenu()
    let item = menu.addItem(withTitle: "BakTune", action: nil, keyEquivalent: "")
    let file = NSMenu()
    let checkItem = file.addItem(withTitle: title("업데이트 확인…", "Check for Updates…"),
      action: #selector(checkNow), keyEquivalent: "")
    checkItem.target = self
    let autoItem = file.addItem(withTitle: title("매주 GitHub에서 새 버전 확인", "Check GitHub weekly"),
      action: #selector(automaticChecks(_:)), keyEquivalent: "")
    autoItem.target = self
    autoItem.state = !probe && preferences.bool(forKey: weekly) ? .on : .off
    file.addItem(.separator())
    file.addItem(
      withTitle: "Quit BakTune", action: #selector(NSApplication.terminate(_:)),
      keyEquivalent: "q")
    menu.setSubmenu(file, for: item)
    NSApp.mainMenu = menu
    if !probe {
      window.makeKeyAndOrderFront(nil)
      NSApp.activate(ignoringOtherApps: true)
      if UpdateCheck.due(enabled: autoItem.state == .on,
          last: preferences.object(forKey: checked) as? Date, now: Date()) {
        check(manual: false)
      }
    } else {
      DispatchQueue.main.asyncAfter(deadline: .now() + 30) { exit(3) }
    }
    let ui = root.appendingPathComponent("UI")
    browser.loadFileURL(ui.appendingPathComponent("connect.html"), allowingReadAccessTo: ui)
  }

  func applicationShouldTerminateAfterLastWindowClosed(_ sender: NSApplication) -> Bool { true }
  func applicationShouldTerminate(_ sender: NSApplication) -> NSApplication.TerminateReply {
    working ? .terminateCancel : .terminateNow
  }

  func webView(
    _ webView: WKWebView, decidePolicyFor action: WKNavigationAction,
    decisionHandler: @escaping (WKNavigationActionPolicy) -> Void
  ) {
    decisionHandler(
      action.request.url?.standardizedFileURL
        == root.appendingPathComponent("UI/connect.html").standardizedFileURL ? .allow : .cancel)
  }

  func webView(_ webView: WKWebView, didFinish navigation: WKNavigation!) {
    guard probe else { return }
    let js = """
      const wait = () => new Promise(r=>setTimeout(r,150));
      await wait();
      if ("\(language)" === "en") {
        if(document.documentElement.lang !== "en" || !document.body.innerText.includes("Which AI do you use?"))
          throw Error("English setup");
        document.querySelectorAll("header button")[1].click();
        await wait();
      }
      if(document.querySelectorAll("input[type=radio]").length !== 2 ||
         document.querySelectorAll("input[type=checkbox]").length !== 3 ||
         !document.body.innerText.includes("어떤 AI와 작업할까요?")) throw Error("Korean setup");
      const theme = document.documentElement.dataset.theme;
      document.querySelector("header button").click();
      document.querySelectorAll("header button")[1].click();
      document.querySelector("input[type=checkbox]").click();
      await wait();
      if (theme === document.documentElement.dataset.theme ||
          !document.body.innerText.includes("Which AI do you use?") ||
          document.querySelector("footer button").disabled ||
          document.body.scrollWidth>innerWidth) throw Error("Theme or controls");
      const primary = getComputedStyle(document.querySelector("footer button"));
      if (primary.color === primary.backgroundColor || primary.backgroundColor === "rgba(0, 0, 0, 0)") throw Error("Invisible primary action");
      document.querySelector("footer button").click();
      await wait();
      if (!document.body.innerText.includes("No WAV files found") ||
          !document.body.innerText.includes("Choose another folder")) throw Error("Empty folder");
      document.querySelectorAll("input[type=checkbox]")[1].click();
      document.querySelectorAll("input[type=checkbox]")[2].click();
      await wait();
      document.querySelector("footer button").click();
      await wait();
      if (!document.body.innerText.includes("Paper Lanterns") ||
          !document.body.innerText.includes("WAV files · 3") ||
          !document.body.innerText.includes("24-bit") ||
          !document.body.innerText.includes("/mcp") ||
          document.querySelectorAll("dt").length !== 3 ||
          document.body.scrollWidth > innerWidth ||
          document.querySelector(".result > button").getBoundingClientRect().bottom > innerHeight)
        throw Error("Recording handoff");
      document.querySelector(".request button").click();
      await wait();
      if (!document.body.innerText.includes("Copied")) throw Error("Copy request");
      document.querySelectorAll("header button")[1].click();
      await wait();
      if (!document.body.innerText.includes("요청 복사") ||
          !document.body.innerText.includes("아직 편집하지 마.")) throw Error("Korean request");
      document.querySelector(".request button").click();
      await wait();
      if (!document.body.innerText.includes("복사됨")) throw Error("Korean copy");
      const song = document.querySelector(".selection bdi");
      song.textContent = "한글로된긴곡이름".repeat(24);
      if (document.body.scrollWidth > innerWidth ||
          document.querySelector(".request button").getBoundingClientRect().bottom > innerHeight)
        throw Error("Long song name");
      document.querySelectorAll("header button")[1].click();
      document.querySelector(".result > button").click();
      await wait();
      document.querySelectorAll("input[type=checkbox]")[1].click();
      document.querySelectorAll("input[type=checkbox]")[2].click();
      await wait();
      document.querySelectorAll("header button")[2].click();
      await wait();
      document.querySelectorAll("input[type=radio]")[1].click();
      await wait();
      if(!document.body.innerText.includes("Review removal")) throw Error("Removal");
      document.querySelectorAll("header button")[2].click();
      await wait();
      document.querySelector("input[type=radio]").click();
      await wait();
      document.querySelector("footer button").click();
      await wait();
      if (!document.body.innerText.includes("Settings saved") ||
          !document.body.innerText.includes("Open the BakTune example") ||
          document.body.innerText.includes("Player connection verified")) throw Error("Unverified connection");
      document.querySelector(".result > button").click();
      await wait();
      document.querySelectorAll("input[type=radio]")[1].click();
      if ("\(language)" === "ko") document.querySelectorAll("header button")[1].click();
      await wait();
      if (document.querySelector("footer").getBoundingClientRect().bottom > innerHeight) throw Error("Action outside viewport");
      return document.body.innerText;
      """
    webView.callAsyncJavaScript(js, arguments: [:], in: nil, in: .page) { result in
      switch result {
      case .success(let value):
        print("PASS", value as Any)
        webView.takeSnapshot(with: nil) { image, _ in
          guard let tiff = image?.tiffRepresentation,
            let data = NSBitmapImageRep(data: tiff)?.representation(using: .png, properties: [:])
          else { exit(4) }
          let target = FileManager.default.temporaryDirectory.appendingPathComponent(
            UUID().uuidString + ".png")
          do { try data.write(to: target, options: .withoutOverwriting) } catch { exit(5) }
          print(target.path)
          exit(0)
        }
      case .failure(let error):
        print(error)
        exit(2)
      }
    }
  }

  func detected() -> [String] {
    let paths = ["/opt/homebrew/bin/", "/usr/local/bin/", home + "/.local/bin/"]
    let apps = ["/Applications/", home + "/Applications/"]
    let checks = [
      "codex": apps.map { $0 + "ChatGPT.app" } + apps.map { $0 + "Codex.app" } + paths.map { $0 + "codex" },
      "desktop": apps.map { $0 + "Claude.app" }, "claude": paths.map { $0 + "claude" },
    ]
    return checks.compactMap { key, files in
      files.contains(where: FileManager.default.fileExists(atPath:)) ? key : nil
    }
  }

  private func marker(_ name: String) -> String? {
    let url = URL(fileURLWithPath: home).appendingPathComponent("Library/Application Support/BakTune")
      .appendingPathComponent(name)
    guard let info = try? url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]),
      info.isRegularFile == true, info.isSymbolicLink == false,
      let size = info.fileSize, size > 0, size < 4096 else { return nil }
    return try? String(contentsOf: url, encoding: .utf8)
  }

  private func busy(_ enabled: Bool) {
    working = enabled
    window.standardWindowButton(.closeButton)?.isEnabled = !enabled
  }

  // Exercise the same picker boundary in the hidden WKWebView probe.
  private func probeFolder() throws -> SongFolder {
    let files = FileManager.default
    let scratch = files.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    try files.createDirectory(at: scratch, withIntermediateDirectories: false)
    defer { try? files.removeItem(at: scratch) }
    let song = scratch.appendingPathComponent("Paper Lanterns")
    try files.createDirectory(at: song, withIntermediateDirectories: false)
    defer { triedProbeFolder = true }
    for name in [".hidden", "session.logicx", "player.app", "song.baktune", "stems"] {
      let directory = song.appendingPathComponent(name)
      try files.createDirectory(at: directory, withIntermediateDirectories: false)
      if name == "stems" && !triedProbeFolder { continue }
      for take in ["Drums.wav", "Guitar.WAV", "Bass.Wav"] {
        try Data([1]).write(to: directory.appendingPathComponent(take))
      }
    }
    try files.createSymbolicLink(at: song.appendingPathComponent("outside.wav"),
      withDestinationURL: song.appendingPathComponent(".hidden/Drums.wav"))
    return try SongFolder.inspect(song, home: scratch)
  }

  func userContentController(
    _ userContentController: WKUserContentController, didReceive message: WKScriptMessage,
    replyHandler reply: @escaping (Any?, String?) -> Void
  ) {
    guard message.frameInfo.isMainFrame, let body = message.body as? [String: Any],
      let action = body["action"] as? String, let clients = body["clients"] as? [String],
      let en = body["en"] as? Bool
    else {
      reply(nil, "Invalid message")
      return
    }
    if action == "language" {
      language = en ? "en" : "ko"
      if !probe { preferences.set(language, forKey: Language.key) }
      let menu = NSApp.mainMenu?.item(at: 0)?.submenu
      menu?.item(at: 0)?.title = title("업데이트 확인…", "Check for Updates…")
      menu?.item(at: 1)?.title = title("매주 GitHub에서 새 버전 확인", "Check GitHub weekly")
      reply([:], nil)
      return
    }
    if action == "detect" {
      reply(["detected": probe ? [] : detected()], nil)
      return
    }
    if action == "copy" {
      guard let text = body["prompt"] as? String, !text.isEmpty, text.count <= 300 else {
        reply(nil, "Invalid request")
        return
      }
      let board = probe ? NSPasteboard.withUniqueName() : NSPasteboard.general
      defer { if probe { board.releaseGlobally() } }
      board.clearContents()
      let written = board.setString(text, forType: .string)
      let copied = written && (!probe || board.string(forType: .string) == text)
      reply(["copied": copied], nil)
      return
    }
    if action == "status" {
      let ready = activated != nil && activated == marker("active") && activated == marker("player-ready")
      reply(["verified": ready], nil)
      return
    }
    if probe {
      if action == "demo" {
        reply(["status": "done"], nil)
      } else if action == "folder" {
        do {
          let song = try probeFolder()
          reply(["status": "done", "song": song.url.lastPathComponent, "count": song.count, "analysisOnly": true], nil)
        } catch let issue as SongFolder.Problem {
          reply(["status": "failed", "issue": issue.rawValue, "song": "Empty song"], nil)
        } catch {
          reply(nil, "Picker probe failed")
        }
      } else {
        reply(nil, "Probe only")
      }
      return
    }
    if action == "stop" {
      scan?.cancel()
      if let cancel { FileManager.default.createFile(atPath: cancel.path, contents: nil) }
      reply([:], nil)
      return
    }
    guard !working, ["folder", "demo", "update", "remove"].contains(action),
      clients.allSatisfy({ ["desktop", "claude", "codex"].contains($0) }),
      clients.isEmpty == !["folder", "demo"].contains(action)
    else {
      reply(nil, "Invalid action")
      return
    }
    if action != "folder" {
      install(action, clients: clients, en: en, song: nil, reply: reply)
      return
    }
    let panel = NSOpenPanel()
    panel.canChooseDirectories = true
    panel.canChooseFiles = false
    panel.resolvesAliases = false
    panel.message = title("한 곡의 WAV 파일을 모아 둔 폴더를 선택하세요.", "Choose the folder containing one song’s WAV files.")
    panel.prompt = title("선택", "Choose")
    guard panel.runModal() == .OK, let url = panel.url else {
      reply([:], nil)
      return
    }
    let base = URL(fileURLWithPath: home)
    let task = Task.detached(priority: .userInitiated) {
      try SongFolder.inspect(url, home: base)
    }
    scan = task
    busy(true)
    Task {
      let result = await task.result
      scan = nil
      busy(false)
      if task.isCancelled {
        reply(["status": "stopped"], nil)
        return
      }
      switch result {
      case .success(let song):
        install(action, clients: clients, en: en, song: song, reply: reply)
      case .failure(let error):
        let issue = (error as? SongFolder.Problem) ?? .unreadable
        reply(["status": "failed", "issue": issue.rawValue, "song": url.lastPathComponent], nil)
      }
    }
  }

  private func install(_ action: String, clients: [String], en: Bool, song: SongFolder?,
    reply: @escaping (Any?, String?) -> Void) {
    func t(_ ko: String, _ english: String) -> String { en ? english : ko }
    let alert = NSAlert()
    let title = t("계속", "Continue")
    let command = song?.url.path ?? "--" + action
    switch action {
    case "folder":
      guard let song else { reply(nil, "No selected song"); return }
      alert.messageText = t("이 폴더를 모든 박튠 연결에 사용할까요?", "Use this folder for all BakTune connections?")
      alert.informativeText =
        command + "\n" + t("하위 폴더 포함 WAV \(song.count)개", "WAV files including subfolders · \(song.count)")
        + "\n\n" + t(
          "녹음은 Mac에 남아요. 파일명과 분석 결과는 AI 서비스로 전송될 수 있어요.",
          "Audio stays on this Mac. Filenames and measurements may reach your AI provider.")
    case "demo":
      alert.messageText = t(
        "모든 박튠 연결을 예제 전용으로 변경할까요?", "Switch all BakTune connections to the example only?")
    case "remove":
      alert.messageText = t(
        "모든 박튠 연결과 설치 파일을 제거할까요?", "Disconnect all clients and uninstall BakTune?")
      alert.informativeText = t(
        "녹음, 비교본, 설정 백업과 수정한 스킬은 남아요.",
        "Recordings, comparisons, settings backups and modified skills are kept.")
    default:
      alert.messageText = t("플러그인을 이 버전으로 업데이트할까요?", "Update the plugin to this version?")
    }
    if !clients.isEmpty {
      let labels = ["desktop": "Claude Desktop", "codex": "ChatGPT (Codex)", "claude": "Claude Code"]
      alert.informativeText += "\n" + t("선택한 앱 · ", "Selected apps · ")
        + clients.compactMap { labels[$0] }.joined(separator: ", ")
    }
    alert.addButton(withTitle: t("취소", "Cancel"))
    alert.addButton(withTitle: action == "remove" ? t("제거", "Remove") : title)
    guard alert.runModal() == .alertSecondButtonReturn else {
      reply([:], nil)
      return
    }
    let marker = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    cancel = marker
    busy(true)
    let proc = Process()
    proc.executableURL = URL(fileURLWithPath: "/bin/bash")
    proc.arguments = [root.appendingPathComponent("setup.sh").path, command] + clients
    proc.environment = [
      "HOME": home,
      "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8", "BAKTUNE_CANCEL": marker.path,
    ]
    if let song {
      proc.environment?["BAKTUNE_SONG_ID"] = song.identity
      proc.environment?["BAKTUNE_SONG_COUNT"] = String(song.count)
    }
    let pipe = Pipe()
    proc.standardOutput = pipe
    proc.standardError = pipe
    DispatchQueue.global(qos: .userInitiated).async {
      let status: Int32
      var output = ""
      do {
        try proc.run()
        let data = pipe.fileHandleForReading.readDataToEndOfFile()
        proc.waitUntilExit()
        status = proc.terminationStatus
        output = String(decoding: data.suffix(900), as: UTF8.self)
      } catch {
        status = 1
        output = error.localizedDescription
      }
      let detail =
        status == 0
        ? output.components(separatedBy: "\n").filter { $0.contains("보존했어요") }.joined(
          separator: "\n") : output
      let lines = output.components(separatedBy: "\n")
      let issue = ["empty", "invalid", "unreadable", "changed"].first { lines.contains("BAKTUNE_SONG_" + $0) }
      DispatchQueue.main.async {
        try? FileManager.default.removeItem(at: marker)
        self.cancel = nil
        self.busy(false)
        self.activated = status == 0 ? self.marker("active") : nil
        var response: [String: Any] = [
          "status": status == 0 ? "done" : status == 75 ? "stopped" : "failed",
          "detail": status == 75 || issue != nil ? "" : detail,
        ]
        if let song {
          response["song"] = song.url.lastPathComponent
          response["count"] = song.count
          response["issue"] = issue
          response["analysisOnly"] = lines.contains("BAKTUNE_SONG_analysis")
        }
        reply(response, nil)
      }
    }
  }
}
