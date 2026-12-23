import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import "modes.js" as Modes

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    readonly property color bgColor: plasmoid.configuration.bgColor || "#ee1e1e2e"
    readonly property color surfaceColor: plasmoid.configuration.surfaceColor || "#cc313244"
    readonly property color inputBgColor: plasmoid.configuration.inputBgColor || "#6611111b"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#7074c7ec"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#74c7ec"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color subtextColor: plasmoid.configuration.subtextColor || "#a6adc8"

    readonly property string helperPath: decodeURIComponent(Qt.resolvedUrl("../code/devdock-helper.py").toString().slice(7))

    property var services: []
    property string dockerError: ""
    property bool ollamaOnline: false
    property var ollamaModels: []
    property var gpuInfo: ({ name: "", used_mb: 0, total_mb: 0, temp: 0, util: 0 })
    property string powerProfile: "balanced"
    property var acer: ({ available: false, mode: "", fan: "auto", rpm: [] })
    property string workMode: "biasa"
    property var health: null
    property int laptopBrightness: -1
    property bool ddcAvailable: false
    property int ddcBrightness: -1
    property string themeMode: "mocha"
    property bool krohnkiteEnabled: false
    property string statusToast: "Siap ☕"
    readonly property bool busy: helper.busy

    readonly property int runningCount: {
        var c = 0
        for (var i = 0; i < services.length; i++) {
            if (services[i].running) c++
        }
        return c
    }

    function runHelper(args, tag) {
        helper.run(args, tag === "status" || tag === "status_ddc")
    }

    function applyState(data) {
        if (!data) return
        if (Array.isArray(data.services)) services = data.services
        dockerError = data.dockerError || ""
        if (data.ollama) {
            ollamaOnline = !!data.ollama.online
            ollamaModels = Array.isArray(data.ollama.models) ? data.ollama.models : []
            if (data.ollama.gpu) gpuInfo = data.ollama.gpu
        }
        if (data.powerProfile !== undefined) powerProfile = data.powerProfile || ""
        if (data.acer) acer = data.acer
        if (data.workMode) workMode = data.workMode
        if (data.health) health = data.health
        if (data.laptopBrightness !== undefined) laptopBrightness = Number(data.laptopBrightness)
        if (data.ddc) {
            ddcAvailable = !!data.ddc.available
            ddcBrightness = Number(data.ddc.brightness)
        }
        if (data.themeMode) themeMode = data.themeMode
        if (data.krohnkiteEnabled !== undefined) krohnkiteEnabled = !!data.krohnkiteEnabled
        if (data.message) statusToast = data.message
        else if (data.error) statusToast = "⚠ " + data.error
    }

    HelperRunner {
        id: helper
        helperPath: root.helperPath
        onReply: data => root.applyState(data)
    }

    Timer {
        interval: 8000
        running: root.expanded
        repeat: true
        onTriggered: root.runHelper("status", "status")
    }

    Component.onCompleted: {
        runHelper("restore", "restore")
        runHelper("status ddc", "status_ddc")
    }
    onExpandedChanged: if (expanded) {
        runHelper("status", "status")
        if (plasmoid.configuration.showHealth) helper.run("health", true)
    }

    compactRepresentation: Item {
        Layout.preferredWidth: pillRow.implicitWidth + 16
        Layout.preferredHeight: 28
        Layout.minimumWidth: 54

        Rectangle {
            anchors { fill: parent; leftMargin: -5; rightMargin: -5 }
            radius: 8
            color: root.textColor
            opacity: hoverArea.containsMouse && !root.expanded ? 0.12 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }

        RowLayout {
            id: pillRow
            anchors.centerIn: parent
            spacing: 6

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: root.runningCount > 0 ? "#a6e3a1" : (root.ollamaModels.length > 0 ? "#f5c2e7" : root.accentColor)
            }

            Text {
                text: Modes.panelText(root.workMode, root.runningCount)
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
                font.bold: true
            }

            Text {
                visible: root.ollamaModels.length > 0
                text: "· AI"
                color: "#f5c2e7"
                font.family: "Nunito"
                font.pixelSize: 12
                font.bold: true
            }
        }

        MouseArea {
            id: hoverArea
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.expanded = !root.expanded
        }
    }

    fullRepresentation: Rectangle {
        Layout.preferredWidth: 420
        Layout.preferredHeight: 790
        Layout.minimumWidth: 370
        Layout.minimumHeight: 480
        radius: 12
        color: root.bgColor

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 9

            // Header
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text {
                        text: "☕ Chino DevDock"
                        color: root.textColor
                        font.family: "Nunito"
                        font.pixelSize: 15
                        font.bold: true
                    }
                    Text {
                        text: root.busy ? "Memproses..." : root.statusToast
                        color: root.subtextColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor
                    implicitWidth: admTxt.implicitWidth + 12; implicitHeight: 24
                    Text {
                        id: admTxt; anchors.centerIn: parent; text: "Adminer"
                        color: root.accentColor; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: Qt.openUrlExternally("http://127.0.0.1:8080")
                    }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor
                    implicitWidth: refTxt.implicitWidth + 12; implicitHeight: 24
                    Text {
                        id: refTxt; anchors.centerIn: parent; text: "↻"
                        color: root.textColor; font.pixelSize: 13; font.bold: true
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: root.runHelper("status ddc", "status_ddc")
                    }
                }
            }

            ScrollView {
                id: page
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                ColumnLayout {
                    width: page.availableWidth
                    spacing: 9

                    HealthRow {
                        visible: plasmoid.configuration.showHealth
                        Layout.fillWidth: true
                        surfaceColor: root.surfaceColor
                        inputBgColor: root.inputBgColor
                        accentColor: root.accentColor
                        textColor: root.textColor
                        subtextColor: root.subtextColor
                        health: root.health
                        onRefresh: { root.health = null; helper.run("health baru", true) }
                    }

                    // Quick Workstation Toggles (Theme, Tiling, Power Profile)
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: quickCol.implicitHeight + 14
                        radius: 12
                        color: root.surfaceColor
                        border.width: 1
                        border.color: "#33b4befe"

                        ColumnLayout {
                            id: quickCol
                            anchors.fill: parent
                            anchors.margins: 8
                            spacing: 7

                            RowLayout {
                                Layout.fillWidth: true
                                spacing: 6

                                Rectangle {
                                    Layout.fillWidth: true
                                    height: 28
                                    radius: 8
                                    color: root.inputBgColor
                                    border.width: 1
                                    border.color: root.accentColor
                                    Text {
                                        anchors.centerIn: parent
                                        text: root.themeMode === "latte" ? "☀ Latte (Day)" : "🌙 Mocha (Night)"
                                        color: root.textColor
                                        font.family: "Nunito"
                                        font.pixelSize: 12
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.runHelper("toggle_theme", "toggle_theme")
                                    }
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    height: 28
                                    radius: 8
                                    color: root.krohnkiteEnabled ? "#33a6e3a1" : root.inputBgColor
                                    border.width: 1
                                    border.color: root.krohnkiteEnabled ? "#a6e3a1" : "#44585b70"
                                    Text {
                                        anchors.centerIn: parent
                                        text: root.krohnkiteEnabled ? "⊞ Tiling: ON" : "⊞ Tiling: OFF"
                                        color: root.krohnkiteEnabled ? "#a6e3a1" : root.subtextColor
                                        font.family: "Nunito"
                                        font.pixelSize: 12
                                        font.bold: true
                                    }
                                    MouseArea {
                                        anchors.fill: parent
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.runHelper("toggle_krohnkite", "toggle_krohnkite")
                                    }
                                }
                            }

                            // Power Profile. Di laptop Acer, kartu "Mode & Kipas" juga mengatur mode daya KDE.
                            RowLayout {
                                visible: !root.acer.available
                                Layout.fillWidth: true
                                spacing: 5
                                Text {
                                    text: "Power:"
                                    color: root.subtextColor
                                    font.family: "Nunito"
                                    font.pixelSize: 12
                                    font.bold: true
                                }
                                Repeater {
                                    model: [
                                        { id: "power-saver", label: "Saver", col: "#a6e3a1" },
                                        { id: "balanced", label: "Balanced", col: "#74c7ec" },
                                        { id: "performance", label: "Perf", col: "#fab387" }
                                    ]
                                    delegate: Rectangle {
                                        Layout.fillWidth: true
                                        height: 24
                                        radius: 6
                                        readonly property bool active: root.powerProfile === modelData.id
                                        readonly property color btnCol: modelData.col
                                        color: active ? Qt.alpha(btnCol, 0.25) : root.inputBgColor
                                        border.width: 1
                                        border.color: active ? modelData.col : "#33585b70"
                                        Text {
                                            anchors.centerIn: parent
                                            text: modelData.label
                                            color: active ? modelData.col : root.subtextColor
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: active
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.runHelper("power_set " + modelData.id, "power")
                                        }
                                    }
                                }
                            }
                        }
                    }

                    WorkModeCard {
                        visible: plasmoid.configuration.showWorkMode
                        Layout.fillWidth: true
                        surfaceColor: root.surfaceColor
                        inputBgColor: root.inputBgColor
                        accentColor: root.accentColor
                        textColor: root.textColor
                        subtextColor: root.subtextColor
                        mode: root.workMode
                        busy: root.busy
                        onChosen: id => root.runHelper("mode_set " + id, "mode")
                    }

                    AcerCard {
                        Layout.fillWidth: true
                        surfaceColor: root.surfaceColor
                        inputBgColor: root.inputBgColor
                        accentColor: root.accentColor
                        textColor: root.textColor
                        subtextColor: root.subtextColor
                        acer: root.acer
                        onModeChosen: id => root.runHelper("acer_mode " + id, "acer")
                        onFanChosen: id => root.runHelper("acer_fan " + id, "acer")
                    }

                    // Brightness Controls (eDP-1 + DP-2 ddcutil)
                    Rectangle {
                        visible: root.laptopBrightness >= 0 || root.ddcAvailable
                        Layout.fillWidth: true
                        implicitHeight: brightCol.implicitHeight + 12
                        radius: 12
                        color: root.surfaceColor
                        border.width: 1
                        border.color: "#33b4befe"

                        ColumnLayout {
                            id: brightCol
                            anchors.fill: parent
                            anchors.margins: 8
                            spacing: 4

                            RowLayout {
                                visible: root.laptopBrightness >= 0
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: "eDP-1"
                                    color: root.subtextColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                    Layout.preferredWidth: 42
                                }
                                Slider {
                                    id: laptopSlider
                                    Layout.fillWidth: true
                                    from: 5; to: 100; stepSize: 5
                                    Kirigami.StyleHints.tickMarkStepSize: -1  // tanpa garis-garis kecil
                                    value: root.laptopBrightness >= 0 ? root.laptopBrightness : 60
                                    onMoved: root.laptopBrightness = Math.round(value)
                                    onPressedChanged: if (!pressed) root.runHelper("brightness_laptop " + Math.round(value), "bright_l")
                                }
                                Text {
                                    text: Math.round(laptopSlider.value) + "%"
                                    color: root.textColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                }
                            }

                            RowLayout {
                                visible: root.ddcAvailable
                                Layout.fillWidth: true
                                spacing: 6
                                Text {
                                    text: "DP-2"
                                    color: root.accentColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                    Layout.preferredWidth: 42
                                }
                                Slider {
                                    id: extSlider
                                    Layout.fillWidth: true
                                    from: 0; to: 100; stepSize: 5
                                    Kirigami.StyleHints.tickMarkStepSize: -1  // tanpa garis-garis kecil
                                    value: root.ddcBrightness >= 0 ? root.ddcBrightness : 70
                                    onMoved: root.ddcBrightness = Math.round(value)
                                    onPressedChanged: if (!pressed) root.runHelper("brightness_ext " + Math.round(value), "bright_e")
                                }
                                Text {
                                    text: Math.round(extSlider.value) + "%"
                                    color: root.textColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                    Layout.preferredWidth: 34
                                    horizontalAlignment: Text.AlignRight
                                }
                            }
                        }
                    }

                    // Ollama & RTX 4050 VRAM Card
                    Rectangle {
                        Layout.fillWidth: true
                        implicitHeight: gpuCol.implicitHeight + 14
                        radius: 12
                        color: root.surfaceColor
                        border.width: 1
                        border.color: root.ollamaModels.length > 0 ? "#66f5c2e7" : "#33b4befe"

                        ColumnLayout {
                            id: gpuCol
                            anchors.fill: parent
                            anchors.margins: 8
                            spacing: 5

                            RowLayout {
                                Layout.fillWidth: true
                                Text {
                                    text: "GPU & Ollama"
                                    color: "#f5c2e7"
                                    font.family: "Nunito"
                                    font.pixelSize: 12
                                    font.bold: true
                                    Layout.fillWidth: true
                                }
                                Text {
                                    visible: root.gpuInfo.total_mb > 0
                                    text: root.gpuInfo.used_mb + "/" + root.gpuInfo.total_mb + " MB · " + root.gpuInfo.temp + "°C"
                                    color: root.subtextColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                }
                            }

                            Text {
                                visible: root.ollamaModels.length === 0
                                text: root.ollamaOnline ? "Ollama idle (0 MB VRAM dimuat)" : "Ollama offline"
                                color: root.subtextColor
                                font.family: "Nunito"
                                font.pixelSize: 12
                            }

                            Repeater {
                                model: root.ollamaModels
                                delegate: RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6
                                    Text {
                                        Layout.fillWidth: true
                                        text: "• " + modelData.name + " (" + modelData.vram_mb + " MB)"
                                        color: root.textColor
                                        font.family: "JetBrainsMono Nerd Font"
                                        font.pixelSize: 12
                                        elide: Text.ElideRight
                                    }
                                    Rectangle {
                                        height: 22
                                        radius: 6
                                        implicitWidth: unlTxt.implicitWidth + 12
                                        color: "#33f38ba8"
                                        border.width: 1
                                        border.color: "#77f38ba8"
                                        Text {
                                            id: unlTxt
                                            anchors.centerIn: parent
                                            text: "Unload"
                                            color: "#f38ba8"
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.runHelper("ollama_unload '" + modelData.name + "'", "unload")
                                        }
                                    }
                                }
                            }
                        }
                    }

                    RpcControlCard {
                        surfaceColor: root.surfaceColor
                        inputBgColor: root.inputBgColor
                        accentColor: root.accentColor
                        textColor: root.textColor
                        subtextColor: root.subtextColor
                    }

                    // DevEnv Docker Databases
                    RowLayout {
                        Layout.fillWidth: true
                        Text {
                            text: "DevEnv Stack (" + root.runningCount + "/" + root.services.length + " aktif)"
                            color: root.accentColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: true
                            Layout.fillWidth: true
                        }
                        Rectangle {
                            visible: root.runningCount > 0
                            height: 20; radius: 6; implicitWidth: stopAllTxt.implicitWidth + 12
                            color: "#33f38ba8"; border.width: 1; border.color: "#55f38ba8"
                            Text {
                                id: stopAllTxt; anchors.centerIn: parent; text: "Stop All"
                                color: "#f38ba8"; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                            }
                            MouseArea {
                                anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                                onClicked: root.runHelper("docker_stop", "docker")
                            }
                        }
                    }

                    Text {
                        visible: root.dockerError !== ""
                        Layout.fillWidth: true
                        text: "Docker: " + root.dockerError
                        color: "#f38ba8"
                        font.family: "Nunito"
                        font.pixelSize: 12
                        wrapMode: Text.Wrap
                    }

                    ColumnLayout {
                        Layout.fillWidth: true
                        spacing: 5

                        Repeater {
                            model: root.services
                            delegate: Rectangle {
                                Layout.fillWidth: true
                                height: 40
                                radius: 8
                                color: modelData.running ? "#22a6e3a1" : root.surfaceColor
                                border.width: 1
                                border.color: modelData.running ? "#66a6e3a1" : "#33585b70"

                                RowLayout {
                                    anchors.fill: parent
                                    anchors.leftMargin: 10
                                    anchors.rightMargin: 8
                                    spacing: 8

                                    Rectangle {
                                        width: 8; height: 8; radius: 4
                                        color: modelData.running ? "#a6e3a1" : "#6c7086"
                                    }

                                    ColumnLayout {
                                        Layout.fillWidth: true
                                        spacing: 0
                                        Text {
                                            Layout.fillWidth: true
                                            text: modelData.label + "  :" + modelData.port
                                            elide: Text.ElideRight
                                            color: root.textColor
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                        Text {
                                            text: modelData.running
                                                ? ("Aktif" + (modelData.mem ? " · RAM " + modelData.mem : ""))
                                                : "Berhenti"
                                            color: modelData.running ? "#a6e3a1" : root.subtextColor
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                        }
                                    }

                                    Rectangle {
                                        height: 24
                                        radius: 6
                                        Layout.preferredWidth: 60
                                        color: modelData.running ? "#33f38ba8" : "#3374c7ec"
                                        border.width: 1
                                        border.color: modelData.running ? "#77f38ba8" : "#7774c7ec"

                                        Text {
                                            id: actTxt
                                            anchors.centerIn: parent
                                            text: modelData.running ? "Stop" : "Start"
                                            color: modelData.running ? "#f38ba8" : "#74c7ec"
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.runHelper((modelData.running ? "docker_stop " : "docker_up ") + modelData.name, "docker")
                                        }
                                    }
                                }
                            }
                        }
                    }
                }
            }
        }
    }
}
