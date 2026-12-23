import QtQuick
import QtQuick.Shapes
import QtQuick.Effects
import QtCore
import Qt.labs.folderlistmodel
import "pilihan.js" as Pilihan

Rectangle {
    id: root
    property int stage
    property url gambar
    property real tinggi: 332
    property real geserX: 0
    property real turun: 4

    // Satu gambar dari ~/.local/share/chino/splash setiap login. Semua mendapat giliran sebelum ada yang berulang.
    Settings {
        id: ingatan
        location: StandardPaths.writableLocation(StandardPaths.GenericCacheLocation) + "/chino-splash.ini"
        property string sudah
    }
    FolderListModel {
        id: kolam
        folder: StandardPaths.writableLocation(StandardPaths.GenericDataLocation) + "/chino/splash"
        nameFilters: ["*.webp"]
        showDirs: false
        onStatusChanged: if (status === FolderListModel.Ready && String(root.gambar) === "") root.pilih()
    }
    function pilih() {
        const semua = []
        for (let i = 0; i < kolam.count; i++) semua.push(kolam.get(i, "fileName"))
        if (!semua.length) { cadangan(); return }
        if (Pilihan.name === null) {
            ingatan.sudah = Pilihan.next(semua, ingatan.sudah.split("/")).join("/")
            ingatan.sync()
        }
        gambar = kolam.folder + "/" + encodeURIComponent(Pilihan.name)
    }
    function cadangan() {  // tidak ada gambar, atau gambarnya rusak
        tinggi = 200
        turun = -24
        gambar = Qt.resolvedUrl("images/tippy.svg")
    }
    readonly property real maju: Math.min(1, (stage + .3) / 6)
    readonly property var pesan: ["Membuka pintu Rabbit House…", "Menggiling biji kopi…", "Menyeduh pelan-pelan…", "Membangunkan Tippy…", "Menata meja…", "Selamat datang ☕"]
    gradient: Gradient {
        GradientStop { position: 0; color: "#141427" }
        GradientStop { position: .6; color: "#1f2145" }
        GradientStop { position: 1; color: "#3a2f5c" }
    }

    Repeater {  // cahaya yang bernapas
        model: [[.16, .22, 230, "#74c7ec"], [.84, .3, 300, "#b4befe"], [.72, .86, 260, "#f5a9cb"], [.24, .84, 200, "#74a8f5"]]
        Shape {
            id: kabut
            required property int index
            required property var modelData
            readonly property real r: modelData[2]
            x: root.width * modelData[0] - r; y: root.height * modelData[1] - r; width: 2 * r; height: 2 * r
            SequentialAnimation on scale {
                loops: Animation.Infinite
                NumberAnimation { from: .9; to: 1.18; duration: 2400 + 500 * kabut.index; easing.type: Easing.InOutSine }
                NumberAnimation { to: .9; duration: 2400 + 500 * kabut.index; easing.type: Easing.InOutSine }
            }
            ShapePath {
                strokeWidth: -1
                fillGradient: RadialGradient {
                    centerX: kabut.r; centerY: kabut.r; focalX: kabut.r; focalY: kabut.r; centerRadius: kabut.r
                    GradientStop { position: 0; color: Qt.alpha(kabut.modelData[3], .26) }
                    GradientStop { position: 1; color: Qt.alpha(kabut.modelData[3], 0) }
                }
                PathAngleArc { centerX: kabut.r; centerY: kabut.r; radiusX: kabut.r; radiusY: kabut.r; sweepAngle: 360 }
            }
        }
    }
    Repeater {  // bintang berkelip
        model: 22
        Rectangle {
            required property int index
            x: root.width * ((index * .7549) % 1); y: root.height * ((index * .5698 + .05) % 1)
            width: 3 + index % 3; height: width; radius: width / 2; color: "#e6e9ff"
            SequentialAnimation on opacity {
                loops: Animation.Infinite
                NumberAnimation { from: .1; to: .8; duration: 700 + 130 * (index % 7); easing.type: Easing.InOutSine }
                NumberAnimation { to: .1; duration: 900 + 110 * (index % 5); easing.type: Easing.InOutSine }
            }
        }
    }
    Repeater {  // kelopak jatuh
        model: 16
        Rectangle {
            id: kelopak
            required property int index
            readonly property real acak: (index * .5698 + .3) % 1
            property real jatuh: 0
            width: 12 + 10 * acak; height: width * .62; radius: height / 2; topLeftRadius: 1
            x: root.width * ((index * .7549 + .1) % 1) + 30 * Math.sin(6.28 * (jatuh * 2 + acak))
            y: -40 + (root.height + 80) * ((acak + jatuh) % 1)
            color: index % 3 ? "#f5c2e7" : "#b4befe"; opacity: .3 + .4 * acak
            NumberAnimation on jatuh { from: 0; to: 1; duration: 6000 + 4000 * kelopak.acak; loops: Animation.Infinite }
            RotationAnimator on rotation { from: 360 * kelopak.acak; to: from + 360; duration: 4200; loops: Animation.Infinite }
        }
    }

    component Telinga: Item {
        id: t
        property real miring
        property real naik: 0
        width: 60; height: 150; rotation: miring; transformOrigin: Item.Bottom
        transform: Translate { y: 130 * (1 - t.naik) }
        Rectangle { anchors.fill: parent; radius: 30; color: "#f4f3ff" }
        Rectangle { anchors { fill: parent; margins: 16; topMargin: 18 } radius: 14; color: "#f5a9cb" }
        SequentialAnimation on naik { PauseAnimation { duration: 520 } NumberAnimation { to: 1; duration: 520; easing.type: Easing.OutBack; easing.overshoot: 2 } }
        SequentialAnimation on rotation {
            loops: Animation.Infinite
            PauseAnimation { duration: 1250 }
            NumberAnimation { to: t.miring * 1.7; duration: 130; easing.type: Easing.OutQuad }
            NumberAnimation { to: t.miring * .7; duration: 130 }
            NumberAnimation { to: t.miring; duration: 300; easing.type: Easing.OutBack }
            PauseAnimation { duration: 500 }
        }
    }

    Item {
        id: lencana
        readonly property real r: 128
        anchors.centerIn: parent; anchors.verticalCenterOffset: -30
        width: 2 * r; height: 2 * r
        NumberAnimation on scale { from: 0; to: 1; duration: 650; easing.type: Easing.OutBack; easing.overshoot: 1.6 }

        Telinga { x: 34; y: -128; miring: -17 }
        Telinga { x: 162; y: -128; miring: 17 }
        Rectangle {
            anchors.fill: parent; radius: width / 2
            gradient: Gradient { GradientStop { position: 0; color: "#c9ecff" } GradientStop { position: .55; color: "#8fb7f7" } GradientStop { position: 1; color: "#8e7fe0" } }
        }
        Item {  // batas gambar: lengkung bawah mengikuti lencana, atasnya bebas supaya kepala keluar
            id: topeng; width: lencana.width; height: lencana.height + 90; y: -90; visible: false; layer.enabled: true
            Rectangle { anchors.fill: parent; topLeftRadius: 0; topRightRadius: 0; bottomLeftRadius: lencana.r; bottomRightRadius: lencana.r }
        }
        Item {
            id: panggung; anchors.fill: topeng
            layer.enabled: true; layer.effect: MultiEffect { maskEnabled: true; maskSource: topeng; maskThresholdMin: .5; maskSpreadAtMin: 1 }
            Image {
                id: chino
                objectName: "gambar"
                onStatusChanged: if (status === Image.Error && !String(source).endsWith("/tippy.svg")) root.cadangan()
                property real naik: 0
                property real napas: 0
                source: root.gambar; sourceSize.height: String(root.gambar).endsWith(".svg") ? 480 : -1; asynchronous: true; smooth: true; mipmap: true
                height: root.tinggi; width: implicitHeight > 0 ? height * implicitWidth / implicitHeight : 0; anchors.horizontalCenter: parent.horizontalCenter; anchors.horizontalCenterOffset: root.geserX
                y: parent.height - height + root.turun + (height + 20) * (1 - naik) - 3 * napas
                transformOrigin: Item.Bottom; rotation: 1.6 * Math.sin(napas * 3.14 - 1.57)
                SequentialAnimation on naik { PauseAnimation { duration: 380 } NumberAnimation { to: 1; duration: 720; easing.type: Easing.OutBack; easing.overshoot: 1.1 } }
                SequentialAnimation on napas {
                    loops: Animation.Infinite
                    NumberAnimation { from: 0; to: 1; duration: 1500; easing.type: Easing.InOutSine }
                    NumberAnimation { to: 0; duration: 1500; easing.type: Easing.InOutSine }
                }
            }
        }
        Shape {  // cincin proses; hanya setengah bawah, supaya tidak memotong wajah
            anchors.fill: parent; preferredRendererType: Shape.CurveRenderer
            ShapePath { strokeColor: "#4a4a78"; strokeWidth: 9; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: lencana.r; centerY: lencana.r; radiusX: lencana.r + 16; radiusY: radiusX; startAngle: 190; sweepAngle: -200 } }
            ShapePath { strokeColor: "#74c7ec"; strokeWidth: 9; fillColor: "transparent"; capStyle: ShapePath.RoundCap; PathAngleArc { centerX: lencana.r; centerY: lencana.r; radiusX: lencana.r + 16; radiusY: radiusX; startAngle: 190; sweepAngle: -tippy.sudut } }
        }
        Image {
            id: tippy
            property real sudut: 200 * root.maju
            property real lompat: 0
            readonly property real rad: (190 - sudut) * Math.PI / 180
            source: "images/tippy.svg"; sourceSize: Qt.size(96, 96); width: 48; height: 48
            x: lencana.r + (lencana.r + 16) * Math.cos(rad) - 24; y: lencana.r + (lencana.r + 16) * Math.sin(rad) - 26 - 9 * lompat
            rotation: 8 * Math.sin(sudut / 6)
            Behavior on sudut { NumberAnimation { duration: 600; easing.type: Easing.InOutCubic } }
            SequentialAnimation on lompat {
                loops: Animation.Infinite
                NumberAnimation { to: 1; duration: 190; easing.type: Easing.OutQuad }
                NumberAnimation { to: 0; duration: 190; easing.type: Easing.InQuad }
                PauseAnimation { duration: 160 }
            }
        }
    }

    Column {
        anchors { horizontalCenter: parent.horizontalCenter; top: lencana.bottom; topMargin: 54 }
        spacing: 4; opacity: 0
        SequentialAnimation on opacity { PauseAnimation { duration: 500 } NumberAnimation { to: 1; duration: 450 } }
        Row {
            anchors.horizontalCenter: parent.horizontalCenter
            Repeater {
                model: "Rabbit House".split("")
                Text {
                    id: huruf
                    required property int index
                    required property string modelData
                    property real geser: 0
                    text: modelData === " " ? "\u00a0" : modelData; color: "#f4f3ff"; font { family: "Nunito"; pixelSize: 38; weight: Font.ExtraBold }
                    transform: Translate { y: huruf.geser }
                    SequentialAnimation on geser {
                        loops: Animation.Infinite
                        PauseAnimation { duration: 900 + 70 * huruf.index }
                        NumberAnimation { to: -9; duration: 170; easing.type: Easing.OutQuad }
                        NumberAnimation { to: 0; duration: 260; easing.type: Easing.OutBounce }
                        PauseAnimation { duration: 1700 - 70 * huruf.index }
                    }
                }
            }
        }
        Text {
            id: kata
            property string isi: root.pesan[Math.max(0, Math.min(5, root.stage - 1))]
            anchors.horizontalCenter: parent.horizontalCenter; color: "#c5ccff"; font { family: "Nunito"; pixelSize: 18; weight: Font.DemiBold }
            Component.onCompleted: text = isi
            onIsiChanged: ganti.restart()
            SequentialAnimation { id: ganti
                NumberAnimation { target: kata; property: "opacity"; to: 0; duration: 110 }
                ScriptAction { script: kata.text = kata.isi }
                NumberAnimation { target: kata; property: "opacity"; to: 1; duration: 180 }
            }
        }
    }
}
