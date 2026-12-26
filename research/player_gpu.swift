// Only run JavaScript generated locally by player_gpu.mjs from trusted sources.
import AppKit
import WebKit

let js = String(decoding: FileHandle.standardInput.readDataToEndOfFile(), as: UTF8.self)
let app = NSApplication.shared
app.setActivationPolicy(.accessory)
let config = WKWebViewConfiguration()
if #available(macOS 14, *) { config.preferences.inactiveSchedulingPolicy = .none }
config.websiteDataStore = .nonPersistent()

let rect = NSRect(x: 0, y: 0, width: 735, height: 259)
let window = NSWindow(contentRect: rect, styleMask: [.titled], backing: .buffered, defer: false)
let view = WKWebView(frame: rect, configuration: config)
window.title = "BakTune synthetic GPU probe"
window.contentView = view
window.center()
app.finishLaunching()
window.orderFrontRegardless()

func send(_ values: [String: Any]) {
    var row = values
    var usage = rusage()
    guard getrusage(RUSAGE_SELF, &usage) == 0 else { exit(4) }
    func ms(_ t: timeval) -> Double { Double(t.tv_sec)*1000 + Double(t.tv_usec)/1000 }
    row["visible"] = window.occlusionState.contains(.visible)
    row["hostCPUms"] = ms(usage.ru_utime) + ms(usage.ru_stime)
    row["hostPeakMiB"] = Double(usage.ru_maxrss) / 1048576
    let data = try! JSONSerialization.data(withJSONObject: row)
    print(String(decoding: data, as: UTF8.self))
    fflush(stdout)
}
let order = CommandLine.arguments.dropFirst().first ?? ""
func block(_ index: Int) {
    guard index < order.count else { send(["done": true]); exit(0) }
    let label = String(Array(order)[index])
    let n = index < 2 ? 120 : 360
    view.evaluateJavaScript("step('\(label)',0)") { _, error in
        guard error == nil else { exit(4) }
        send(["start": label])
        let start = DispatchTime.now()
        var last = start, worst = 0.0, work = 0.0, visible = true
        func tick(_ i: Int) {
            let deadline = start + .nanoseconds(i * 1000000000 / 60)
            DispatchQueue.main.asyncAfter(deadline: deadline) {
                let now = DispatchTime.now()
                visible = visible && window.occlusionState.contains(.visible)
                worst = max(worst, Double(now.uptimeNanoseconds - last.uptimeNanoseconds)/1e6)
                last = now
                view.evaluateJavaScript("step('\(label)',\(i))") { _, error in
                    guard error == nil else { exit(5) }
                    let end = DispatchTime.now().uptimeNanoseconds
                    work += Double(end - now.uptimeNanoseconds)/1e6
                    if i < n { tick(i+1); return }
                    send(["end": label, "n": n, "elapsed": Double(end-start.uptimeNanoseconds)/1e6,
                          "worst": worst, "roundTrip": work, "allVisible": visible])
                    block(index+1)
                }
            }
        }
        tick(1)
    }
}
view.evaluateJavaScript(js) { _, error in
    guard error == nil else { send(["error":"fixture failed"]); exit(1) }
    block(0)
}
DispatchQueue.main.asyncAfter(deadline: .now() + 150) { exit(2) }
app.run()
