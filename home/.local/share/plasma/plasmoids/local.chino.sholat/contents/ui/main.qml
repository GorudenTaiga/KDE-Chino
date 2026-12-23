import QtQuick
import QtQuick.Layouts
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support
import "waktu.js" as Waktu

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property color bgColor: plasmoid.configuration.bgColor
    readonly property color surfaceColor: plasmoid.configuration.surfaceColor
    readonly property color inputBgColor: plasmoid.configuration.inputBgColor
    readonly property color accentColor: plasmoid.configuration.accentColor
    readonly property color textColor: plasmoid.configuration.textColor
    readonly property color subtextColor: plasmoid.configuration.subtextColor
    readonly property color darkText: "#11111b"

    readonly property string script: decodeURIComponent(Qt.resolvedUrl("../code/chino_sholat.py").toString().slice(7))

    property date now: new Date()
    property var days: null
    property string city: ""
    property string source: ""
    property bool approx: false
    property string problem: ""
    property bool loaded: false
    property bool choosing: false
    property var cities: []
    property bool searched: false
    property string pending: ""  // perintah yang sedang berjalan
    property real checked: 0

    readonly property var next: Waktu.state(days, now)
    readonly property string title: next.kind !== "none" ? next.title
        : !loaded ? "Jadwal sholat" : !city ? "Pilih kota" : "Jadwal belum diperbarui"

    toolTipMainText: title
    toolTipSubText: next.left

    function quote(text) {
        return "'" + text.replace(/'/g, "'\\''") + "'"
    }

    function run(args) {
        if (pending) return
        if (!args.startsWith("cari")) checked = Date.now()
        pending = "python3 " + quote(script) + " " + args
        helper.connectSource(pending)
    }

    // Setiap jam, saat hari berganti, atau 10 menit setelah gagal. Hampir selalu tanpa internet.
    function tick() {
        const before = Waktu.key(now)
        now = new Date()
        const age = Date.now() - checked
        if (Waktu.key(now) !== before || age < 0 || age > (problem ? 600000 : 3600000)) run("status")
    }

    P5Support.DataSource {
        id: helper
        engine: "executable"
        onNewData: (command, data) => {
            disconnectSource(command)
            root.pending = ""
            let reply = null
            try { reply = JSON.parse(data["stdout"]) } catch (e) { }
            if (!reply) {
                root.problem = "Jadwal tidak bisa dibaca."
                return
            }
            if (reply.cities) {
                root.cities = reply.cities
                root.searched = !reply.error
                root.problem = reply.error || ""
                return
            }
            root.days = reply.days
            root.city = reply.city
            root.source = reply.source
            root.approx = reply.approx
            root.problem = reply.error
            root.loaded = true
            root.now = new Date()
            if (root.city && !root.problem && / (pilih|lokasi)/.test(command)) root.choosing = false
        }
    }

    Timer {
        interval: 10000
        running: true
        repeat: true
        onTriggered: root.tick()
    }
    Component.onCompleted: run("status")
    onExpandedChanged: expanded => {
        if (!expanded) return
        tick()
        choosing = loaded && !city
    }

    compactRepresentation: Item {
        id: compact
        readonly property bool bright: root.next.kind === "soon" || root.next.kind === "now"
        readonly property color ink: bright ? root.darkText : root.textColor
        Layout.preferredWidth: content.implicitWidth + 22
        Layout.minimumWidth: Layout.preferredWidth
        Layout.preferredHeight: 28

        Rectangle {
            objectName: "pill"
            anchors.fill: parent
            anchors.topMargin: 3
            anchors.bottomMargin: 3
            radius: 8
            color: root.next.kind === "soon" ? "#f9e2af" : root.next.kind === "now" ? root.accentColor
                : Qt.alpha(root.accentColor, hover.containsMouse && !root.expanded ? 0.3 : 0.18)
            Behavior on color { ColorAnimation { duration: 300 } }
        }

        RowLayout {
            id: content
            anchors.centerIn: parent
            spacing: 6
            Moon { tint: compact.bright ? root.darkText : root.accentColor }
            Text {
                text: root.title
                color: compact.ink
                font.family: "Nunito"
                font.pixelSize: 13
                font.weight: Font.ExtraBold
            }
            Text {
                visible: text !== ""
                text: root.next.left
                color: compact.ink
                font.family: "Nunito"
                font.pixelSize: 13
                font.weight: Font.DemiBold
            }
        }

        MouseArea {
            id: hover
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = !root.expanded
        }
    }

    component Label: Text {
        color: root.textColor
        font.family: "Nunito"
        font.pixelSize: 13
        elide: Text.ElideRight
    }

    component Link: Label {
        id: link
        property bool enabledNow: root.pending === ""
        signal clicked()
        color: root.accentColor
        font.bold: true
        opacity: enabledNow ? 1 : 0.5
        MouseArea {
            anchors.fill: parent
            anchors.margins: -5
            cursorShape: Qt.PointingHandCursor
            onClicked: if (link.enabledNow) link.clicked()
        }
    }

    fullRepresentation: Rectangle {
        Layout.preferredWidth: 340
        Layout.preferredHeight: 500
        Layout.minimumWidth: 310
        Layout.minimumHeight: 460
        radius: 12
        color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"  // di panel, latarnya dari popup Plasma

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 16
            spacing: 4

            RowLayout {
                Layout.fillWidth: true
                spacing: 10
                Label {
                    text: "Jadwal sholat"
                    font.pixelSize: 18
                    font.weight: Font.ExtraBold
                    Layout.fillWidth: true
                }
                Link {
                    enabledNow: true
                    text: root.choosing ? "Batal" : Waktu.cityText(root.city)
                    visible: !root.choosing || root.city !== ""
                    onClicked: { root.choosing = !root.choosing; root.cities = []; root.searched = false }
                }
            }

            Label {
                Layout.fillWidth: true
                text: root.choosing ? "Pilih kota yang jadwalnya dipakai" : Waktu.dateText(root.now)
                color: root.subtextColor
            }

            Rectangle {
                visible: !root.choosing
                Layout.fillWidth: true
                Layout.preferredHeight: 84
                Layout.topMargin: 6
                Layout.bottomMargin: 4
                radius: 12
                gradient: Gradient {
                    orientation: Gradient.Horizontal
                    GradientStop { position: 0; color: root.accentColor }
                    GradientStop { position: 1; color: "#b4befe" }
                }
                Column {
                    anchors { left: parent.left; right: tippy.left; leftMargin: 16; rightMargin: 8; verticalCenter: parent.verticalCenter }
                    Label {
                        width: parent.width
                        text: root.next.kind === "none" ? (root.city ? "Kota: " + Waktu.cityText(root.city) : "Belum ada jadwal")
                            : root.next.kind === "now" ? "Sudah masuk waktu" : root.next.name + " dalam"
                        color: root.darkText
                        font.pixelSize: 14
                        font.bold: true
                    }
                    Label {
                        width: parent.width
                        text: root.next.kind === "none" ? root.title : root.next.kind === "now" ? root.next.name : root.next.left.replace(" lagi", "").replace("mnt", "menit")
                        color: root.darkText
                        font.pixelSize: root.next.kind === "none" ? 15 : 26
                        font.weight: Font.Black
                    }
                }
                Image {
                    id: tippy
                    source: "../images/tippy.svg"
                    sourceSize: Qt.size(116, 116)
                    width: 58
                    height: 58
                    anchors { right: parent.right; rightMargin: 14; verticalCenter: parent.verticalCenter }
                }
            }

            Repeater {
                model: root.choosing ? [] : Waktu.rows(root.days, root.now)
                delegate: Rectangle {
                    id: row
                    required property var modelData
                    readonly property color ink: modelData.phase === "past" ? root.subtextColor : root.textColor
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    radius: 8
                    color: modelData.phase === "next" ? Qt.alpha(root.accentColor, 0.2) : "transparent"
                    Label {
                        anchors { left: parent.left; leftMargin: 12; verticalCenter: parent.verticalCenter }
                        text: row.modelData.name
                        color: row.modelData.phase === "next" ? root.accentColor : row.ink
                        font.pixelSize: row.modelData.small ? 13 : 15
                        font.bold: true
                    }
                    Label {
                        anchors { right: parent.right; rightMargin: 12; verticalCenter: parent.verticalCenter }
                        text: row.modelData.time
                        color: row.ink
                        font.family: "JetBrainsMono Nerd Font"
                        font.pixelSize: row.modelData.small ? 13 : 15
                        font.bold: true
                    }
                }
            }

            Item {
                visible: !root.choosing && Waktu.rows(root.days, root.now).length === 0
                Layout.fillHeight: true
            }

            CityPicker {
                visible: root.choosing
                Layout.fillWidth: true
                Layout.fillHeight: true
                Layout.topMargin: 6
                inputBgColor: root.inputBgColor
                accentColor: root.accentColor
                textColor: root.textColor
                subtextColor: root.subtextColor
                cities: root.cities
                searched: root.searched
                onSearch: text => { root.pending ? again.restart() : root.run("cari " + root.quote(text)); again.text = text }
                onChosen: id => root.run("pilih " + root.quote(id))
                Timer {  // ketikan terakhir tidak boleh hilang saat pencarian sebelumnya belum selesai
                    id: again
                    property string text
                    interval: 200
                    onTriggered: root.pending ? restart() : root.run("cari " + root.quote(text))
                }
            }

            Label {
                visible: text !== ""
                Layout.fillWidth: true
                text: root.problem
                color: "#fab387"
                wrapMode: Text.Wrap
                elide: Text.ElideNone
            }

            RowLayout {
                Layout.fillWidth: true
                Layout.topMargin: 4
                spacing: 12
                Label {
                    Layout.fillWidth: true
                    text: root.pending && !root.choosing ? "Memperbarui..."
                        : !root.city ? "Sumber: Kemenag"
                        : (root.source === "manual" ? "Dipilih sendiri" : root.approx ? "Perkiraan lokasi" : "Lokasi perangkat") + " · Kemenag"
                    color: root.subtextColor
                }
                Link {
                    text: "Pakai lokasi"
                    visible: root.choosing
                    onClicked: root.run("lokasi")
                }
                Link {
                    text: "Perbarui"
                    visible: !root.choosing && root.city !== ""
                    onClicked: root.run("perbarui")
                }
            }
        }
    }
}
