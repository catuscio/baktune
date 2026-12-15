import Cocoa
import WebKit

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
    let frame = NSRect(x: 0, y: 0, width: probe ? 820 : 920, height: 650)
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
      DispatchQueue.main.asyncAfter(deadline: .now() + 15) { exit(3) }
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
      if(!document.body.innerText.includes("Retry")) throw Error("Retry");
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
          document.body.innerText.includes("Player connection verified")) throw Error("Unverified connection");
      document.querySelector(".result button").click();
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
    if action == "status" {
      let directory = URL(fileURLWithPath: home).appendingPathComponent("Library/Application Support/BakTune")
      func marker(_ name: String) -> String? {
        let url = directory.appendingPathComponent(name)
        guard let info = try? url.resourceValues(forKeys: [.isRegularFileKey, .isSymbolicLinkKey, .fileSizeKey]),
          info.isRegularFile == true, info.isSymbolicLink == false,
          let size = info.fileSize, size > 0, size < 4096 else { return nil }
        return try? String(contentsOf: url, encoding: .utf8)
      }
      let active = marker("active")
      reply(["verified": active != nil && active == marker("player-ready")], nil)
      return
    }
    if probe {
      if action == "demo" {
        reply(["status": "done"], nil)
        return
      }
      reply(nil, "Probe only")
      return
    }
    if action == "stop" {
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
    func t(_ ko: String, _ english: String) -> String { en ? english : ko }
    let alert = NSAlert()
    let title = t("계속", "Continue")
    var command = "--" + action
    switch action {
    case "folder":
      let panel = NSOpenPanel()
      panel.canChooseDirectories = true
      panel.canChooseFiles = false
      panel.message = t("이 곡의 WAV 폴더를 선택하세요", "Select the WAV folder for one song")
      guard panel.runModal() == .OK, let folder = panel.url else {
        reply([:], nil)
        return
      }
      command = folder.path
      alert.messageText = t(
        "이 폴더를 모든 박튠 연결에 사용할까요?", "Use this folder for every BakTune connection?")
      alert.informativeText =
        command + "\n\n"
        + t(
          "하위 폴더를 포함한 파일명과 분석 결과가 AI에 전달될 수 있어요.",
          "Names and measurements from this folder and subfolders may reach your AI provider.")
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
      alert.informativeText += "\n" + clients.compactMap { labels[$0] }.joined(separator: ", ")
    }
    alert.addButton(withTitle: t("취소", "Cancel"))
    alert.addButton(withTitle: action == "remove" ? t("제거", "Remove") : title)
    guard alert.runModal() == .alertSecondButtonReturn else {
      reply([:], nil)
      return
    }
    let marker = FileManager.default.temporaryDirectory.appendingPathComponent(UUID().uuidString)
    cancel = marker
    working = true
    window.standardWindowButton(.closeButton)?.isEnabled = false
    let proc = Process()
    proc.executableURL = URL(fileURLWithPath: "/bin/bash")
    proc.arguments = [root.appendingPathComponent("setup.sh").path, command] + clients
    proc.environment = [
      "HOME": home,
      "PATH": "/usr/bin:/bin", "LANG": "en_US.UTF-8", "BAKTUNE_CANCEL": marker.path,
    ]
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
      DispatchQueue.main.async {
        try? FileManager.default.removeItem(at: marker)
        self.cancel = nil
        self.working = false
        self.window.standardWindowButton(.closeButton)?.isEnabled = true
        reply(
          [
            "status": status == 0 ? "done" : status == 75 ? "stopped" : "failed",
            "detail": status == 75 ? "" : detail,
          ], nil)
      }
    }
  }
}
