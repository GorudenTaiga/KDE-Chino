import QtQuick

Canvas {
    property color tint: "#74c7ec"
    implicitWidth: 15
    implicitHeight: 15
    onTintChanged: requestPaint()
    onPaint: {
        const c = getContext("2d")
        c.reset()
        c.fillStyle = tint
        c.beginPath(); c.arc(7, 8, 6.3, 0, 7); c.fill()
        c.globalCompositeOperation = "destination-out"
        c.beginPath(); c.arc(10.2, 6, 5.3, 0, 7); c.fill()
    }
}
