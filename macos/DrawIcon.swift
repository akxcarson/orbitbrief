import AppKit
import CoreGraphics
import ImageIO
import UniformTypeIdentifiers

let colorSpace = CGColorSpace(name: CGColorSpace.sRGB)!

func ink(_ color: UInt32, opacity: CGFloat = 1) -> CGColor {
    let channels = [16, 8, 0].map { CGFloat((color >> $0) & 255) / 255 }
    return CGColor(colorSpace: colorSpace, components: channels + [opacity])!
}

func rounded(_ x: CGFloat, _ y: CGFloat, _ width: CGFloat, _ height: CGFloat, _ radius: CGFloat) -> CGPath {
    CGPath(roundedRect: CGRect(x: x, y: y, width: width, height: height), cornerWidth: radius, cornerHeight: radius, transform: nil)
}

func fill(_ context: CGContext, _ shape: CGPath, _ color: CGColor) {
    context.setFillColor(color)
    context.addPath(shape)
    context.fillPath()
}

func gradient(_ context: CGContext, _ shape: CGPath, _ colors: [UInt32], from start: CGPoint, to end: CGPoint) {
    context.saveGState()
    context.addPath(shape)
    context.clip()
    let wash = CGGradient(colorsSpace: colorSpace, colors: colors.map { ink($0) } as CFArray, locations: nil)!
    context.drawLinearGradient(wash, start: start, end: end, options: [.drawsBeforeStartLocation, .drawsAfterEndLocation])
    context.restoreGState()
}

func polygon(_ points: [CGPoint]) -> CGPath {
    let path = CGMutablePath()
    path.addLines(between: points)
    path.closeSubpath()
    return path
}

func renderIcon(size: Int) -> CGImage {
    let context = CGContext(data: nil, width: size, height: size, bitsPerComponent: 8, bytesPerRow: 0,
                            space: colorSpace, bitmapInfo: CGImageAlphaInfo.premultipliedLast.rawValue)!
    context.translateBy(x: 0, y: CGFloat(size))
    context.scaleBy(x: CGFloat(size) / 1024, y: -CGFloat(size) / 1024)

    fill(context, rounded(80, 91, 864, 857, 204), ink(0x060A13, opacity: 0.2))
    let tile = rounded(80, 74, 864, 864, 204)
    gradient(context, tile, [0x23344D, 0x121E31, 0x090F1D],
             from: CGPoint(x: 114, y: 66), to: CGPoint(x: 880, y: 944))
    context.saveGState()
    context.addPath(tile)
    context.clip()
    context.addPath(rounded(83, 77, 858, 858, 201))
    context.setStrokeColor(ink(0x9DBDE6, opacity: 0.23))
    context.setLineWidth(3)
    context.strokePath()

    // Two arcs share a diagonal gap with the orbit, so the mark reads at desktop sizes.
    context.translateBy(x: 512, y: 501)
    context.rotate(by: -.pi / 5.9)
    let ring = CGMutablePath()
    ring.addEllipse(in: CGRect(x: -229, y: -229, width: 458, height: 458))
    ring.addEllipse(in: CGRect(x: -165, y: -165, width: 330, height: 330))
    context.saveGState()
    context.addPath(ring)
    context.clip(using: .evenOdd)
    let arcs = CGMutablePath()
    arcs.addRect(CGRect(x: -240, y: -243, width: 480, height: 189))
    arcs.addRect(CGRect(x: -240, y: 54, width: 480, height: 189))
    gradient(context, arcs, [0xF3FAFF, 0xC5E9F6, 0x75BFEC],
             from: CGPoint(x: -113, y: -239), to: CGPoint(x: 83, y: 255))
    context.restoreGState()

    let orbit = polygon([CGPoint(x: -320, y: 22), CGPoint(x: -274, y: -22),
                         CGPoint(x: 320, y: -22), CGPoint(x: 274, y: 22)])
    gradient(context, orbit, [0x69C0EF, 0xC6F1FF, 0xF3FBFF],
             from: CGPoint(x: -320, y: 0), to: CGPoint(x: 320, y: 0))
    context.restoreGState()
    return context.makeImage()!
}

let destination = URL(fileURLWithPath: CommandLine.arguments[1], isDirectory: true)
try FileManager.default.createDirectory(at: destination, withIntermediateDirectories: true)
for points in [16, 32, 128, 256, 512] {
    for scale in [1, 2] {
        let suffix = scale == 2 ? "@2x" : ""
        let url = destination.appendingPathComponent("icon_\(points)x\(points)\(suffix).png")
        let encoder = CGImageDestinationCreateWithURL(url as CFURL, UTType.png.identifier as CFString, 1, nil)!
        CGImageDestinationAddImage(encoder, renderIcon(size: points * scale), nil)
        guard CGImageDestinationFinalize(encoder) else { fatalError("Could not write \(url.lastPathComponent)") }
    }
}
