pragma ComponentBehavior: Bound
import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import Qt.labs.platform as Platform
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    preferredRepresentation: fullRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property string homeDir: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    readonly property string spriteBase: "file://" + homeDir + "/Pictures/Chino-Sprites/"

    readonly property color bgColor: plasmoid.configuration.bgColor || "#e61e1e2e"
    readonly property color surfaceColor: plasmoid.configuration.surfaceColor || "#cc313244"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#8074c7ec"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#74c7ec"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color subtextColor: plasmoid.configuration.subtextColor || "#a6adc8"

    readonly property bool animateFloat: plasmoid.configuration.animateFloat !== false
    readonly property bool moving: animateFloat && visible && !cover.covered
    readonly property int autoQuoteMinutes: plasmoid.configuration.autoQuoteMinutes !== undefined ? plasmoid.configuration.autoQuoteMinutes : 20
    readonly property int bubbleDurationMs: plasmoid.configuration.bubbleDurationMs > 0 ? plasmoid.configuration.bubbleDurationMs : 6500

    readonly property var costumes: [
        { name: "Witch 2026", file: "chino_2026_chara.webp", line: "Sapu terbang & lentera biru siap menemani coding malam ini! ✨" },
        { name: "Conductor 2023", file: "chino_2023_conductor.webp", line: "Tiket Galaxy Express sudah di tangan, tujuannya produktivitas! 🚂" },
        { name: "Clockwork II", file: "chino_2024_clockwork2.png", line: "Lagi dengerin musik apa? Jangan lupa sesekali istirahat ya ♪" },
        { name: "REGENE 2020", file: "chino_2020_regene.png", line: "Tippy bilang kamu sudah fokus kerja hari ini... hebat ☕" },
        { name: "Clockwork I", file: "chino_2019_clockwork.png", line: "Classic Tippy juga ikut memantau dari samping~ 🐰" },
        { name: "Diva Idol", file: "chino_2018_daydream.png", line: "Semangat terus ya, jangan biarkan bug bikin mood turun ★" },
        { name: "Chronicle Mage", file: "chino_2017_chronicle.png", line: "Sihir kopi hangat Rabbit House: fokus +25%! ✨" },
        { name: "Magical 2015", file: "chino_2015_magical.png", line: "Pyon~ Sendok ajaib siap mengaduk ide baru! 🪄" }
    ]

    readonly property var companions: [
        { name: "Tippy Conductor", f1: "tippy_2023_op1.png", f2: "tippy_2023_op2.png" },
        { name: "Tippy Classic", f1: "tippy_2020.png", f2: "" },
        { name: "Mecha-Tippy", f1: "chino_tippy_2024.png", f2: "" },
        { name: "Black Bunny", f1: "chino_2015_mas1.png", f2: "" },
        { name: "Angel Bunny", f1: "chino_2015_mas2.png", f2: "" },
        { name: "Off", f1: "", f2: "" }
    ]

    Costume {
        id: costume
        count: root.costumes.length
        style: plasmoid.configuration.costumeStyle
        base: plasmoid.configuration.costumeIndex
        pickedDay: plasmoid.configuration.costumeDay
        day: dayOf(reminders.now || Date.now() / 1000)
        workMode: reminders.mode
        onSave: (index, day) => {
            plasmoid.configuration.costumeDay = day
            plasmoid.configuration.costumeIndex = index
        }
    }
    readonly property int safeCompanionIdx: {
        var idx = Number(plasmoid.configuration.companionIndex || 0)
        return ((idx % companions.length) + companions.length) % companions.length
    }

    readonly property var activeCostume: costumes[costume.index]
    readonly property var activeCompanion: companions[safeCompanionIdx]

    property bool tippyBlinking: false
    property bool bubbleVisible: false
    property string bubbleText: ""
    readonly property string shownText: reminders.text || (bubbleVisible ? bubbleText : "")
    property real bobY: 0
    property real tippyBobY: 0
    property real jumpOffset: 0
    property real jumpScaleX: 1.0
    property real jumpScaleY: 1.0
    property string reactionGlyph: "☕"
    property real reactionOpacity: 0
    property real reactionY: 0

    readonly property var generalLines: [
        "Selamat datang di Rabbit House. Mau kopi Arabica atau blend? ☕",
        "Jangan lupa minum air putih di sela-sela ngoding ya.",
        "Tippy kelihatannya ngantuk di atas kepala... pelan-pelan saja kerjanya 🐰",
        "Kalau layar terasa penuh, istirahat sebentar 5 menit itu membantu lho.",
        "Aku bisa menemani di sudut layar sementara kamu merapikan tugas!",
        "Cocoa-san berisik lagi, tapi suasana jadi hangat... ☕",
        "Klik ganda karakterku kalau mau cepat berganti kostum~"
    ]

    P5Support.DataSource {
        id: cmdSource
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            disconnectSource(sourceName)
        }
    }

    function localPath(place) {
        return decodeURIComponent(Platform.StandardPaths.writableLocation(place).toString().replace("file://", ""))
    }

    function closeBubble() {
        if (reminders.text) reminders.dismiss()
        else bubbleVisible = false
    }

    function timeGreeting() {
        var h = new Date().getHours()
        if (h >= 5 && h < 11) return "Selamat pagi! Kopi hangat dulu sebelum mulai beraktivitas ☕"
        if (h >= 11 && h < 15) return "Sudah siang, jangan lewatkan makan siangmu ya~"
        if (h >= 15 && h < 19) return "Sore yang tenang... pas sekali buat menyeduh teh atau kopi 🌤"
        return "Sudah malam. Jangan begadang terlalu larut ya, jaga kesehatan 🌙"
    }

    function showQuote(customText) {
        if (customText && customText.length > 0) {
            bubbleText = customText
        } else if (reminders.text) {
            return  // sapaan biasa tidak menimpa kabar
        } else {
            const pool = [timeGreeting(), activeCostume.line].concat(generalLines)
            const pick = Math.floor(Math.random() * pool.length)
            bubbleText = pool[pick]
        }
        bubbleVisible = true
        bubbleHideTimer.restart()
    }

    function triggerReaction(glyph, quote) {
        reactionGlyph = glyph || "💙"
        bounceAnim.restart()
        reactionAnim.restart()
        if (quote !== undefined) showQuote(quote)
        else showQuote("")
    }

    function nextCostume(delta) {
        costume.choose(costume.index + delta)
        triggerReaction("✨", activeCostume.name + ": " + activeCostume.line)
    }

    function cycleCompanion() {
        var nxt = (safeCompanionIdx + 1) % companions.length
        plasmoid.configuration.companionIndex = nxt
        triggerReaction("🐰", "Pendamping: " + companions[nxt].name)
    }

    function toggleDesktopTheme() {
        cmdSource.connectSource("chino-theme toggle")
        triggerReaction("🎨", "Mengganti tema Rabbit House Latte ↔ Mocha!")
    }

    DesktopCover {
        id: cover
        screenGeometry: Plasmoid.containment.screenGeometry
    }

    Reminders {
        id: reminders
        runtimeDir: root.localPath(Platform.StandardPaths.RuntimeLocation)
        cacheDir: root.localPath(Platform.StandardPaths.GenericCacheLocation)
        covered: cover.covered
        primary: Plasmoid.containment.screen === 0
        remindRam: plasmoid.configuration.remindRam
        remindBackup: plasmoid.configuration.remindBackup
        breakMinutes: plasmoid.configuration.breakMinutes
        onNotify: (kind, text) => {
            // Yang penting saja menembus "jangan ganggu".
            const options = kind === "ram" ? "--urgency=critical --icon=dialog-warning" : "--icon=appointment-soon"
            const title = kind === "ram" ? "RAM hampir penuh" : "Waktunya istirahat"
            const body = text.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/'/g, "'\\''")
            cmdSource.connectSource("notify-send --app-name=Chino " + options + " '" + title + "' '" + body + "'")
        }
    }

    Timer {
        id: bubbleHideTimer
        interval: root.bubbleDurationMs
        repeat: false
        onTriggered: root.bubbleVisible = false
    }

    Timer {
        id: autoQuoteTimer
        interval: Math.max(1, root.autoQuoteMinutes) * 60000
        running: root.autoQuoteMinutes > 0 && !reminders.quiet
        repeat: true
        onTriggered: root.showQuote("")
    }

    Timer {
        id: blinkIntervalTimer
        interval: 3600
        running: root.moving && root.activeCompanion.f2 !== ""
        repeat: true
        onTriggered: blinkPulseTimer.restart()
    }

    Timer {
        id: blinkPulseTimer
        interval: 170
        repeat: false
        onTriggered: root.tippyBlinking = false
        onRunningChanged: if (running) root.tippyBlinking = true
    }

    // Throttled idle breathing (~35 FPS) instead of per-vsync 165Hz/260Hz redraws
    Timer {
        id: floatTimer
        interval: 28
        repeat: true
        running: root.moving
        property real elapsedMs: 0
        onTriggered: {
            elapsedMs = (elapsedMs + interval) % 57000
            root.bobY = -1 - 4 * Math.sin(elapsedMs * Math.PI / 1900)
            if (root.activeCompanion.f1 !== "") {
                root.tippyBobY = -0.5 + 4.5 * Math.sin(elapsedMs * Math.PI / 1500)
            } else if (root.tippyBobY !== 0) {
                root.tippyBobY = 0
            }
        }
    }

    SequentialAnimation {
        id: bounceAnim
        ParallelAnimation {
            NumberAnimation { target: root; property: "jumpOffset"; to: -16; duration: 150; easing.type: Easing.OutQuad }
            NumberAnimation { target: root; property: "jumpScaleX"; to: 0.94; duration: 150; easing.type: Easing.OutQuad }
            NumberAnimation { target: root; property: "jumpScaleY"; to: 1.06; duration: 150; easing.type: Easing.OutQuad }
        }
        ParallelAnimation {
            NumberAnimation { target: root; property: "jumpOffset"; to: 0; duration: 240; easing.type: Easing.OutBounce }
            NumberAnimation { target: root; property: "jumpScaleX"; to: 1.03; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: root; property: "jumpScaleY"; to: 0.97; duration: 140; easing.type: Easing.OutQuad }
        }
        ParallelAnimation {
            NumberAnimation { target: root; property: "jumpScaleX"; to: 1.0; duration: 140; easing.type: Easing.OutQuad }
            NumberAnimation { target: root; property: "jumpScaleY"; to: 1.0; duration: 140; easing.type: Easing.OutQuad }
        }
    }

    ParallelAnimation {
        id: reactionAnim
        SequentialAnimation {
            NumberAnimation { target: root; property: "reactionOpacity"; from: 0; to: 1; duration: 150 }
            PauseAnimation { duration: 450 }
            NumberAnimation { target: root; property: "reactionOpacity"; to: 0; duration: 350 }
        }
        NumberAnimation { target: root; property: "reactionY"; from: 12; to: -32; duration: 950; easing.type: Easing.OutCubic }
    }

    compactRepresentation: Item {
        Layout.preferredWidth: 32
        Layout.preferredHeight: 32

        Image {
            anchors.fill: parent
            anchors.margins: 2
            source: root.spriteBase + (root.tippyBlinking ? "tippy_2023_op2.png" : "tippy_2023_op1.png")
            sourceSize.width: 96
            sourceSize.height: 96
            fillMode: Image.PreserveAspectFit
            smooth: true
            asynchronous: true
        }

        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = !root.expanded
        }
    }

    component MascotIconBtn: Rectangle {
        id: btn
        required property string iconText
        property color iconColor: root.textColor
        property int iconSize: 12
        property bool boldIcon: false
        signal clicked()

        Layout.preferredWidth: 20
        Layout.preferredHeight: 20
        radius: height / 2
        color: btnMa.containsMouse ? root.surfaceColor : "transparent"

        Text {
            anchors.centerIn: parent
            text: btn.iconText
            color: btn.iconColor
            font.pixelSize: btn.iconSize
            font.bold: btn.boldIcon
        }
        MouseArea {
            id: btnMa
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: btn.clicked()
        }
    }

    fullRepresentation: Item {
        id: stage
        implicitWidth: 240
        implicitHeight: 320
        Layout.preferredWidth: 240
        Layout.preferredHeight: 320
        Layout.minimumWidth: 160
        Layout.minimumHeight: 220

        HoverHandler {
            id: stageHover
        }

        // Speech Bubble
        Rectangle {
            id: speechBubble
            anchors.top: parent.top
            anchors.left: parent.left
            anchors.right: parent.right
            anchors.margins: 6
            height: Math.min(84, bubbleLabel.implicitHeight + 16)
            radius: 12
            color: root.bgColor
            border.width: 1
            border.color: root.borderColor
            visible: root.shownText !== ""
            opacity: root.shownText !== "" ? 1 : 0
            z: 20

            Behavior on opacity {
                NumberAnimation { duration: 180 }
            }

            MouseArea {
                anchors.fill: parent
                cursorShape: Qt.PointingHandCursor
                onClicked: root.closeBubble()
            }

            RowLayout {
                anchors.fill: parent
                anchors.leftMargin: 10
                anchors.rightMargin: 8
                anchors.topMargin: 6
                anchors.bottomMargin: 6
                spacing: 6

                Text {
                    id: bubbleLabel
                    Layout.fillWidth: true
                    text: root.shownText
                    textFormat: Text.PlainText
                    color: root.textColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    wrapMode: Text.WordWrap
                    maximumLineCount: 4
                    elide: Text.ElideRight
                }

                Text {
                    text: "✕"
                    color: root.subtextColor
                    font.pixelSize: 12
                    MouseArea {
                        anchors.fill: parent
                        anchors.margins: -4
                        cursorShape: Qt.PointingHandCursor
                        onClicked: root.closeBubble()
                    }
                }
            }
        }

        // Floating Character Stage
        Item {
            id: spriteStage
            anchors.fill: parent
            anchors.topMargin: 28
            anchors.bottomMargin: 32

            // Floating Tippy / Bunny Companion
            Image {
                id: companionSprite
                visible: root.activeCompanion.f1 !== ""
                width: Math.min(72, parent.width * 0.30)
                height: width
                anchors.right: parent.right
                anchors.bottom: parent.bottom
                anchors.rightMargin: 4
                anchors.bottomMargin: 18
                transform: Translate { y: root.tippyBobY + root.jumpOffset * 0.5 }
                source: root.activeCompanion.f1
                    ? (root.spriteBase + (root.tippyBlinking && root.activeCompanion.f2 ? root.activeCompanion.f2 : root.activeCompanion.f1))
                    : ""
                sourceSize.width: 128
                sourceSize.height: 128
                fillMode: Image.PreserveAspectFit
                smooth: true
                asynchronous: true
                z: 5

                layer.enabled: true
                layer.effect: DropShadow {
                    horizontalOffset: 0
                    verticalOffset: 3
                    radius: 8
                    samples: 11
                    cached: true
                    color: "#4411111b"
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.cycleCompanion()
                }
            }

            // Main Chino Sprite
            Image {
                id: chinoSprite
                anchors.fill: parent
                anchors.rightMargin: root.activeCompanion.f1 !== "" ? 18 : 0
                source: root.spriteBase + root.activeCostume.file
                sourceSize.width: 320
                sourceSize.height: 320
                fillMode: Image.PreserveAspectFit
                smooth: true
                asynchronous: true
                transformOrigin: Item.Bottom
                transform: [
                    Scale {
                        origin.x: chinoSprite.width / 2
                        origin.y: chinoSprite.height
                        xScale: root.jumpScaleX
                        yScale: root.jumpScaleY
                    },
                    Translate {
                        y: root.bobY + root.jumpOffset
                    }
                ]

                layer.enabled: true
                layer.effect: DropShadow {
                    horizontalOffset: 0
                    verticalOffset: 5
                    radius: 10
                    samples: 13
                    cached: true
                    color: "#4811111b"
                }

                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: root.triggerReaction(Math.random() < 0.5 ? "☕" : "💙")
                    onDoubleClicked: root.nextCostume(1)
                }
            }

            // Floating Sparkle / Heart Reaction
            Text {
                anchors.horizontalCenter: chinoSprite.horizontalCenter
                anchors.top: chinoSprite.top
                anchors.topMargin: 8
                text: root.reactionGlyph
                font.pixelSize: 20
                opacity: root.reactionOpacity
                transform: Translate { y: root.reactionY }
                z: 15
            }
        }

        // Subtle Frosted Action Pill (shows on hover or while bubble is open)
        Rectangle {
            id: actionBar
            anchors.horizontalCenter: parent.horizontalCenter
            anchors.bottom: parent.bottom
            anchors.bottomMargin: 4
            height: 26
            width: barRow.implicitWidth + 14
            radius: height / 2
            color: root.bgColor
            border.width: 1
            border.color: root.borderColor
            visible: opacity > 0.02
            opacity: (stageHover.hovered || root.shownText !== "") ? 1.0 : 0.0
            z: 25

            Behavior on opacity {
                NumberAnimation { duration: 160 }
            }

            RowLayout {
                id: barRow
                anchors.centerIn: parent
                spacing: 4

                MascotIconBtn {
                    iconText: "‹"
                    iconColor: root.accentColor
                    iconSize: 13
                    boldIcon: true
                    onClicked: root.nextCostume(-1)
                }

                Text {
                    text: root.activeCostume.name
                    color: root.textColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                }

                MascotIconBtn {
                    iconText: "›"
                    iconColor: root.accentColor
                    iconSize: 13
                    boldIcon: true
                    onClicked: root.nextCostume(1)
                }

                Rectangle {
                    Layout.preferredWidth: 1
                    Layout.preferredHeight: 12
                    color: root.borderColor
                }

                MascotIconBtn {
                    iconText: "🐰"
                    onClicked: root.cycleCompanion()
                }

                MascotIconBtn {
                    iconText: "💬"
                    onClicked: root.triggerReaction("✨")
                }

                MascotIconBtn {
                    iconText: "🎨"
                    onClicked: root.toggleDesktopTheme()
                }
            }
        }
    }
}
