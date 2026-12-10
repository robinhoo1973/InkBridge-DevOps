import AppKit
import Foundation

// overlay <input.png> <output.png> <label>
guard CommandLine.arguments.count >= 4,
      let image = NSImage(contentsOfFile: CommandLine.arguments[1]),
      let tiff = image.tiffRepresentation,
      let rep = NSBitmapImageRep(data: tiff) else {
    exit(1)
}

let width = rep.pixelsWide
let height = rep.pixelsHigh
let label = CommandLine.arguments[3]
let fontSize = max(20.0, CGFloat(width) / 50.0)
let font = NSFont.boldSystemFont(ofSize: fontSize)
let attributes: [NSAttributedString.Key: Any] = [
    .font: font,
    .foregroundColor: NSColor.white,
]
let text = NSAttributedString(string: label, attributes: attributes)
let textSize = text.size()

NSGraphicsContext.saveGraphicsState()
NSGraphicsContext.current = NSGraphicsContext(bitmapImageRep: rep)
let box = NSRect(
    x: 16,
    y: CGFloat(height) - textSize.height - 28,
    width: textSize.width + 32,
    height: textSize.height + 20
)
NSColor(calibratedWhite: 0, alpha: 0.78).setFill()
box.fill()
text.draw(at: NSPoint(x: 32, y: CGFloat(height) - textSize.height - 18))
NSGraphicsContext.restoreGraphicsState()

guard let png = rep.representation(using: .png, properties: [:]) else {
    exit(1)
}
do {
    try png.write(to: URL(fileURLWithPath: CommandLine.arguments[2]))
} catch {
    exit(1)
}
