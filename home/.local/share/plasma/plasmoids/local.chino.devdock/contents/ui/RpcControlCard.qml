import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.plasma.plasma5support as P5Support

Rectangle {
    id: rpcCard

    required property color surfaceColor
    required property color inputBgColor
    required property color accentColor
    required property color textColor
    required property color subtextColor

    property bool popupExpanded: false
    property bool expanded: false
    property bool rpcEnabled: true
    property bool serviceActive: false
    property string assetMode: "auto"
    property string activeSummary: "Memuat status..."
    property var displayCfg: ({
        pomodoro: true,
        pomodoro_note: true,
        pomodoro_timer: true,
        mpris: true,
        mpris_title: true,
        mpris_artist: true,
        mpris_album_art: true,
        mpris_timestamps: true,
        mpris_player_name: true,
        dev_context: true,
        dev_app_name: true,
        dev_project_name: false,
        dev_devenv_count: true,
        dev_timestamps: true,
        small_icon: true,
        idle_fallback: false
    })

    readonly property string helperCmd: "python3 \"$HOME/.local/bin/chino-discord-rpc.py\" "

    Layout.fillWidth: true
    implicitHeight: mainCol.implicitHeight + 14
    radius: 12
    color: rpcCard.surfaceColor
    border.width: 1
    border.color: rpcCard.rpcEnabled ? "#55b4befe" : "#33585b70"

    P5Support.DataSource {
        id: rpcExec
        engine: "executable"
        connectedSources: []
        onNewData: function(sourceName, data) {
            var out = (data["stdout"] || "").trim()
            if (sourceName.indexOf("status --json") >= 0 && out.length > 0) {
                try {
                    var parsed = JSON.parse(out)
                    rpcCard.serviceActive = !!parsed.service_active
                    if (parsed.config) {
                        rpcCard.rpcEnabled = !!parsed.config.enabled
                        if (parsed.config.display) rpcCard.displayCfg = parsed.config.display
                        if (parsed.config.branding && parsed.config.branding.asset_mode) {
                            rpcCard.assetMode = parsed.config.branding.asset_mode
                        }
                    }
                    if (parsed.preview_activity && parsed.preview_activity.details) {
                        rpcCard.activeSummary = parsed.preview_activity.details
                    } else if (!rpcCard.rpcEnabled) {
                        rpcCard.activeSummary = "Disembunyikan (Master OFF)"
                    } else {
                        rpcCard.activeSummary = "Idle (tidak ada aktivitas aktif)"
                    }
                } catch (e) {
                    rpcCard.activeSummary = "Status RPC tersedia"
                }
            } else {
                rpcCard.refreshStatus()
            }
            disconnectSource(sourceName)
        }
    }

    function refreshStatus() {
        rpcExec.connectSource(rpcCard.helperCmd + "status --json")
    }

    function runRpcCmd(args) {
        rpcExec.connectSource(rpcCard.helperCmd + args)
    }

    onPopupExpandedChanged: if (popupExpanded) refreshStatus()

    Timer {
        interval: 15000
        running: rpcCard.popupExpanded
        repeat: true
        onTriggered: rpcCard.refreshStatus()
    }

    component TogglePill: Rectangle {
        property string label: ""
        property bool active: false
        signal clicked()

        height: 22
        radius: 6
        implicitWidth: pillLbl.implicitWidth + 12
        color: active ? Qt.alpha(rpcCard.accentColor, 0.24) : rpcCard.inputBgColor
        border.width: 1
        border.color: active ? rpcCard.accentColor : "#33585b70"

        Text {
            id: pillLbl
            anchors.centerIn: parent
            text: parent.label
            color: parent.active ? rpcCard.accentColor : rpcCard.subtextColor
            font.family: "Nunito"
            font.pixelSize: 12
            font.bold: parent.active
        }
        MouseArea {
            anchors.fill: parent
            cursorShape: Qt.PointingHandCursor
            onClicked: parent.clicked()
        }
    }

    ColumnLayout {
        id: mainCol
        anchors.fill: parent
        anchors.margins: 8
        spacing: 6

        RowLayout {
            Layout.fillWidth: true
            spacing: 6

            Rectangle {
                width: 8
                height: 8
                radius: 4
                color: (rpcCard.serviceActive && rpcCard.rpcEnabled) ? "#a6e3a1" : (rpcCard.rpcEnabled ? "#f9e2af" : "#6c7086")
            }

            ColumnLayout {
                Layout.fillWidth: true
                spacing: 0
                Text {
                    text: "Discord Rich Presence"
                    color: "#b4befe"
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                }
                Text {
                    Layout.fillWidth: true
                    text: rpcCard.activeSummary
                    color: rpcCard.subtextColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    elide: Text.ElideRight
                }
            }

            Rectangle {
                height: 22
                radius: 6
                implicitWidth: masterTxt.implicitWidth + 12
                color: rpcCard.rpcEnabled ? "#33a6e3a1" : "#33f38ba8"
                border.width: 1
                border.color: rpcCard.rpcEnabled ? "#77a6e3a1" : "#77f38ba8"
                Text {
                    id: masterTxt
                    anchors.centerIn: parent
                    text: rpcCard.rpcEnabled ? "ON" : "OFF"
                    color: rpcCard.rpcEnabled ? "#a6e3a1" : "#f38ba8"
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: rpcCard.runRpcCmd("toggle enabled")
                }
            }

            Rectangle {
                height: 22
                radius: 6
                implicitWidth: expTxt.implicitWidth + 10
                color: rpcCard.inputBgColor
                border.width: 1
                border.color: "#44585b70"
                Text {
                    id: expTxt
                    anchors.centerIn: parent
                    text: rpcCard.expanded ? "▴" : "⚙"
                    color: rpcCard.textColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                }
                MouseArea {
                    anchors.fill: parent
                    cursorShape: Qt.PointingHandCursor
                    onClicked: {
                        rpcCard.expanded = !rpcCard.expanded
                        if (rpcCard.expanded) rpcCard.refreshStatus()
                    }
                }
            }
        }

        ColumnLayout {
            visible: rpcCard.expanded
            Layout.fillWidth: true
            spacing: 5

            Text {
                text: "Sumber Aktivitas:"
                color: rpcCard.subtextColor
                font.family: "Nunito"
                font.pixelSize: 12
                font.bold: true
            }

            Flow {
                Layout.fillWidth: true
                spacing: 4
                TogglePill { label: "Pomodoro"; active: !!rpcCard.displayCfg.pomodoro; onClicked: rpcCard.runRpcCmd("toggle pomodoro") }
                TogglePill { label: "Musik"; active: !!rpcCard.displayCfg.mpris; onClicked: rpcCard.runRpcCmd("toggle mpris") }
                TogglePill { label: "Coding/IDE"; active: !!rpcCard.displayCfg.dev_context; onClicked: rpcCard.runRpcCmd("toggle dev_context") }
                TogglePill { label: "Idle Status"; active: !!rpcCard.displayCfg.idle_fallback; onClicked: rpcCard.runRpcCmd("toggle idle_fallback") }
            }

            Text {
                text: "Detail & Privasi (Klik untuk Sembunyikan/Tampilkan):"
                color: rpcCard.subtextColor
                font.family: "Nunito"
                font.pixelSize: 12
                font.bold: true
            }

            Flow {
                Layout.fillWidth: true
                spacing: 4
                TogglePill { label: "Catatan Fokus"; active: !!rpcCard.displayCfg.pomodoro_note; onClicked: rpcCard.runRpcCmd("toggle pomodoro_note") }
                TogglePill { label: "Judul Lagu"; active: !!rpcCard.displayCfg.mpris_title; onClicked: rpcCard.runRpcCmd("toggle mpris_title") }
                TogglePill { label: "Cover Album"; active: !!rpcCard.displayCfg.mpris_album_art; onClicked: rpcCard.runRpcCmd("toggle mpris_album_art") }
                TogglePill { label: "Nama App"; active: !!rpcCard.displayCfg.dev_app_name; onClicked: rpcCard.runRpcCmd("toggle dev_app_name") }
                TogglePill { label: "Project Git"; active: !!rpcCard.displayCfg.dev_project_name; onClicked: rpcCard.runRpcCmd("toggle dev_project_name") }
                TogglePill { label: "DevEnv"; active: !!rpcCard.displayCfg.dev_devenv_count; onClicked: rpcCard.runRpcCmd("toggle dev_devenv_count") }
                TogglePill { label: "Timer"; active: !!rpcCard.displayCfg.dev_timestamps || !!rpcCard.displayCfg.pomodoro_timer || !!rpcCard.displayCfg.mpris_timestamps; onClicked: rpcCard.runRpcCmd("toggle timestamps") }
                TogglePill { label: "Badge Kecil"; active: !!rpcCard.displayCfg.small_icon; onClicked: rpcCard.runRpcCmd("toggle small_icon") }
            }

            RowLayout {
                Layout.fillWidth: true
                spacing: 4
                Text {
                    text: "Preset:"
                    color: rpcCard.subtextColor
                    font.family: "Nunito"
                    font.pixelSize: 12
                    font.bold: true
                }
                Repeater {
                    model: ["full", "balanced", "privacy", "minimal"]
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 20
                        radius: 6
                        color: rpcCard.inputBgColor
                        border.width: 1
                        border.color: "#44585b70"
                        Text {
                            anchors.centerIn: parent
                            text: modelData
                            color: rpcCard.textColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: rpcCard.runRpcCmd("preset " + modelData)
                        }
                    }
                }
            }
        }
    }
}
