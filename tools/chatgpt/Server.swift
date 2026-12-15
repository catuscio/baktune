// Read-only stdio prototype for the built-in example on Apple silicon.
import Foundation

typealias Object = [String: Any]
enum Failure: Error { case invalid }
struct Selection: Decodable {
    let approved: String?
    let sha256: String?
    let drySha256: String?
    let flag: Bool
    let invalid: Bool?
    let unknown: Bool?
}
struct Snapshot: Decodable {
    let revision: UInt64
    let schema: Int
    let project: String
    let mode: String
    let saved: [String: Selection?]
}

func status() throws -> Object {
    guard let home = ProcessInfo.processInfo.environment["HOME"] else { throw Failure.invalid }
    let url = URL(fileURLWithPath: home).resolvingSymlinksInPath()
        .appendingPathComponent("Library/Application Support/BakTune/Paper Lanterns.baktune/decisions/snapshot.json")
    guard url.resolvingSymlinksInPath().path == url.path else { throw Failure.invalid }
    guard FileManager.default.fileExists(atPath: url.path) else {
        return ["opened": false, "selections_complete": false, "sections": []]
    }
    let attrs = try url.resourceValues(forKeys: [.fileSizeKey, .isRegularFileKey])
    guard attrs.isRegularFile == true, let bytes = attrs.fileSize, bytes <= 4194304 else { throw Failure.invalid }
    let decoder = JSONDecoder()
    let state = try decoder.decode(Snapshot.self, from: Data(contentsOf: url))
    guard state.schema == 2, state.mode == "review",
          state.project == "drum-tighten:example:paper-v1",
          Set(state.saved.keys) == ["1", "2"] else { throw Failure.invalid }
    let manifest = URL(fileURLWithPath: CommandLine.arguments[0]).deletingLastPathComponent()
        .appendingPathComponent("paper_v1.json")
    let hashes = try decoder.decode([String: [String: [String]]].self, from: Data(contentsOf: manifest))
    var rows: [Object] = []
    var complete = true
    for key in ["1", "2"] {
        let row = state.saved[key] ?? nil
        let choice = row?.approved ?? ""
        let valid = hashes[key]?[choice] == [row?.sha256 ?? "", row?.drySha256 ?? ""]
            && row?.invalid != true && row?.unknown != true
        let revisit = row?.flag ?? false
        complete = complete && valid && !revisit
        rows.append(["section": Int(key)!, "selected": valid ? choice as Any : NSNull(),
                     "revisit": revisit, "needs_choice": !valid || revisit])
    }
    return ["opened": true, "song": "Paper Lanterns", "revision": state.revision,
            "sections": rows, "selections_complete": complete]
}

func serve(_ request: Object) -> Object? {
    guard let id = request["id"], let method = request["method"] as? String else { return nil }
    let params = request["params"] as? Object ?? [:]
    var reply: Object = ["jsonrpc": "2.0", "id": id]
    switch method {
    case "initialize":
        let version = params["protocolVersion"] as? String ?? ""
        let supported = ["2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25"]
        reply["result"] = ["protocolVersion": supported.contains(version) ? version : "2025-11-25",
            "capabilities": ["tools": Object()], "serverInfo": ["name": "baktune-demo", "version": "0.1.0"]]
    case "ping":
        reply["result"] = Object()
    case "tools/list":
        let tool: Object = ["name": "demo_decisions",
            "description": "Read the two Paper Lanterns example choices and revisit flags.",
            "inputSchema": ["type": "object", "properties": Object(), "additionalProperties": false],
            "annotations": ["readOnlyHint": true, "openWorldHint": false, "destructiveHint": false]]
        reply["result"] = ["tools": [tool]]
    case "tools/call":
        guard params["name"] as? String == "demo_decisions",
              params["arguments"] == nil || (params["arguments"] as? Object)?.isEmpty == true else {
            reply["error"] = ["code": -32602, "message": "Only demo_decisions with no arguments is supported"]
            return reply
        }
        do {
            let result = try status()
            let text = String(decoding: try JSONSerialization.data(withJSONObject: result), as: UTF8.self)
            reply["result"] = ["content": [["type": "text", "text": text]], "structuredContent": result]
        } catch {
            reply["result"] = ["isError": true, "content": [["type": "text", "text": "Reopen the BakTune example to check your choices."]]]
        }
    default:
        reply["error"] = ["code": -32601, "message": "Unsupported method"]
    }
    return reply
}

while let line = readLine() {
    autoreleasepool {
        guard let input = try? JSONSerialization.jsonObject(with: Data(line.utf8)) as? Object,
              let output = serve(input),
              var body = try? JSONSerialization.data(withJSONObject: output) else { return }
        body.append(10)
        FileHandle.standardOutput.write(body)
    }
}
