// Run the synthetic probe emitted by player_cost.mjs --webkit on stdin.
// Use only trusted repository sources. No project files or persistent storage.
import AppKit
import WebKit

let app = NSApplication.shared
let config = WKWebViewConfiguration()
config.websiteDataStore = .nonPersistent()
let view = WKWebView(frame: CGRect(x: 0, y: 0, width: 900, height: 500), configuration: config)
let js = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
view.evaluateJavaScript(js) { value, error in
    if let error {
        print(error)
        exit(1)
    }
    let json = try! JSONSerialization.data(withJSONObject: value!)
    print(String(decoding: json, as: UTF8.self))
    exit(0)
}
DispatchQueue.main.asyncAfter(deadline: .now() + 60) { exit(2) }
app.run()
