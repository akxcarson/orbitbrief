import AppKit
import Foundation

let root = URL(string: "http://127.0.0.1:18742/")!
let workspace = NSWorkspace.shared
func explain(_ text: String) {
    NSApplication.shared.setActivationPolicy(.regular)
    NSApp.activate(ignoringOtherApps: true)
    let alert = NSAlert()
    alert.messageText = "轨道日报"
    alert.informativeText = text
    alert.runModal()
}
func openReader(_ attempt: Int) {
    var request = URLRequest(url: root.appendingPathComponent("status"))
    request.timeoutInterval = 2
    URLSession.shared.dataTask(with: request) { data, response, _ in
        DispatchQueue.main.async {
            if let data = data, let state = try? JSONSerialization.jsonObject(with: data) as? [String: Any], (state["application"] as? String) == "orbitbrief" {
                workspace.open(root)
                exit(0)
            }
            if attempt == 0 {
                let kick = Process()
                kick.executableURL = URL(fileURLWithPath: "/bin/launchctl")
                kick.arguments = ["kickstart","gui/\(getuid())/io.orbitbrief.reader"]
                try? kick.run()
            }
            if attempt < 5 {
                DispatchQueue.main.asyncAfter(deadline: .now() + .seconds(1)) { openReader(attempt + 1) }
            } else {
                explain("本机日报服务尚未就绪。请稍后重新打开。")
                exit(1)
            }
        }
    }.resume()
}
openReader(0)
RunLoop.main.run()
