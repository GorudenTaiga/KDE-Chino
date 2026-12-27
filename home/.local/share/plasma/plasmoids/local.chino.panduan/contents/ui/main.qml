import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import "../code/panduan.js" as Panduan

PlasmoidItem {
    id: root

    preferredRepresentation: compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground
    toolTipMainText: "Panduan KDE-Chino & Linux"
    toolTipSubText: "Shortcut, command chino-*, perintah esensial Linux & contoh pemakaian"

    readonly property color bgColor: plasmoid.configuration.bgColor || "#ee1e1e2e"
    readonly property color surfaceColor: plasmoid.configuration.surfaceColor || "#cc313244"
    readonly property color inputBgColor: plasmoid.configuration.inputBgColor || "#6611111b"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#7074c7ec"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#74c7ec"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color subtextColor: plasmoid.configuration.subtextColor || "#a6adc8"

    property string selectedCat: "all"
    property string searchQuery: ""
    property string copiedExample: ""
    readonly property var filteredEntries: Panduan.filterEntries(Panduan.ENTRIES, selectedCat, searchQuery)

    function copyText(example) {
        clipHelper.text = example
        clipHelper.selectAll()
        clipHelper.copy()
        clipHelper.deselect()
        copiedExample = example
        copiedReset.restart()
    }

    Timer {
        id: copiedReset
        interval: 1500
        onTriggered: root.copiedExample = ""
    }

    TextEdit {
        id: clipHelper
        visible: false
    }

    compactRepresentation: Item {
        Layout.preferredWidth: content.implicitWidth + 16
        Layout.minimumWidth: Layout.preferredWidth
        Layout.preferredHeight: 28

        Rectangle {
            anchors { fill: parent; leftMargin: -5; rightMargin: -5 }
            radius: 8
            color: root.textColor
            opacity: hover.containsMouse && !root.expanded ? 0.12 : 0
            Behavior on opacity { NumberAnimation { duration: 120 } }
        }

        RowLayout {
            id: content
            anchors.centerIn: parent
            spacing: 6
            Kirigami.Icon {
                Layout.preferredWidth: 16
                Layout.preferredHeight: 16
                source: Plasmoid.icon || "help-contents"
            }
            Text {
                text: "Panduan"
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
                font.bold: true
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

    fullRepresentation: Rectangle {
        Layout.preferredWidth: 560
        Layout.preferredHeight: 540
        Layout.minimumWidth: 420
        Layout.minimumHeight: 380
        radius: 12
        color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 8

            // Header
            RowLayout {
                Layout.fillWidth: true
                spacing: 8

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text {
                        text: "📖 Panduan KDE-Chino & Linux"
                        color: root.textColor
                        font.family: "Nunito"
                        font.pixelSize: 15
                        font.bold: true
                    }
                    Text {
                        text: root.filteredEntries.length + " topik siap pakai · klik Salin pada contoh perintah"
                        color: root.subtextColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }
            }

            // Search box
            Rectangle {
                Layout.fillWidth: true
                height: 34
                radius: 8
                color: root.inputBgColor
                border.width: 1
                border.color: searchField.activeFocus ? root.accentColor : "#44585b70"

                RowLayout {
                    anchors.fill: parent
                    anchors.leftMargin: 10
                    anchors.rightMargin: 8
                    spacing: 6

                    TextInput {
                        id: searchField
                        Layout.fillWidth: true
                        color: root.textColor
                        font.family: "Nunito"
                        font.pixelSize: 13
                        clip: true
                        text: root.searchQuery
                        onTextChanged: root.searchQuery = text
                        Text {
                            visible: !searchField.text
                            text: "Cari command, shortcut, atau topik (mis. brankas, docker, chmod, rg)..."
                            color: root.subtextColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            anchors.verticalCenter: parent.verticalCenter
                            elide: Text.ElideRight
                            width: parent.width
                        }
                    }

                    Rectangle {
                        visible: root.searchQuery !== ""
                        width: 22
                        height: 22
                        radius: 6
                        color: "#33f38ba8"
                        Text {
                            anchors.centerIn: parent
                            text: "×"
                            color: "#f38ba8"
                            font.pixelSize: 13
                            font.bold: true
                        }
                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: { searchField.text = ""; root.searchQuery = "" }
                        }
                    }
                }
            }

            // Category tabs
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Repeater {
                    model: Panduan.CATEGORIES
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 28
                        radius: 6
                        readonly property bool active: root.selectedCat === modelData.id
                        color: active ? "#3374c7ec" : root.surfaceColor
                        border.width: 1
                        border.color: active ? root.accentColor : "#33585b70"

                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            color: active ? root.accentColor : root.textColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: active
                            elide: Text.ElideRight
                        }

                        MouseArea {
                            anchors.fill: parent
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.selectedCat = modelData.id
                        }
                    }
                }
            }

            // Guide cards list
            ScrollView {
                id: page
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                ScrollBar.horizontal.policy: ScrollBar.AlwaysOff

                ColumnLayout {
                    width: page.availableWidth
                    spacing: 8

                    Text {
                        visible: root.filteredEntries.length === 0
                        Layout.fillWidth: true
                        horizontalAlignment: Text.AlignHCenter
                        padding: 20
                        text: "Tidak ada panduan yang cocok dengan '" + root.searchQuery + "'"
                        color: root.subtextColor
                        font.family: "Nunito"
                        font.pixelSize: 13
                    }

                    Repeater {
                        model: root.filteredEntries
                        delegate: Rectangle {
                            Layout.fillWidth: true
                            implicitHeight: cardCol.implicitHeight + 18
                            radius: 8
                            color: root.surfaceColor
                            border.width: 1
                            border.color: "#3374c7ec"

                            ColumnLayout {
                                id: cardCol
                                anchors.fill: parent
                                anchors.margins: 9
                                spacing: 5

                                RowLayout {
                                    Layout.fillWidth: true
                                    spacing: 6

                                    Text {
                                        Layout.fillWidth: true
                                        text: modelData.title
                                        color: root.textColor
                                        font.family: "Nunito"
                                        font.pixelSize: 13
                                        font.bold: true
                                        wrapMode: Text.Wrap
                                    }

                                    Rectangle {
                                        height: 22
                                        radius: 6
                                        implicitWidth: catTxt.implicitWidth + 12
                                        color: "#22b4befe"
                                        border.width: 1
                                        border.color: "#55b4befe"
                                        Text {
                                            id: catTxt
                                            anchors.centerIn: parent
                                            text: modelData.catLabel
                                            color: "#b4befe"
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }
                                    }

                                    Rectangle {
                                        height: 22
                                        radius: 6
                                        implicitWidth: cpTxt.implicitWidth + 14
                                        readonly property bool justCopied: root.copiedExample === modelData.example
                                        color: justCopied ? "#33a6e3a1" : "#2274c7ec"
                                        border.width: 1
                                        border.color: justCopied ? "#88a6e3a1" : "#6674c7ec"

                                        Text {
                                            id: cpTxt
                                            anchors.centerIn: parent
                                            text: parent.justCopied ? "Disalin ✓" : "Salin"
                                            color: parent.justCopied ? "#a6e3a1" : root.accentColor
                                            font.family: "Nunito"
                                            font.pixelSize: 12
                                            font.bold: true
                                        }

                                        MouseArea {
                                            anchors.fill: parent
                                            cursorShape: Qt.PointingHandCursor
                                            onClicked: root.copyText(modelData.example)
                                        }
                                    }
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.syntax
                                    color: root.accentColor
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 12
                                    font.bold: true
                                    wrapMode: Text.Wrap
                                }

                                Text {
                                    Layout.fillWidth: true
                                    text: modelData.desc
                                    color: root.subtextColor
                                    font.family: "Nunito"
                                    font.pixelSize: 12
                                    wrapMode: Text.Wrap
                                }

                                Rectangle {
                                    Layout.fillWidth: true
                                    implicitHeight: exTxt.implicitHeight + 10
                                    radius: 6
                                    color: root.inputBgColor
                                    border.width: 1
                                    border.color: "#22585b70"

                                    Text {
                                        id: exTxt
                                        anchors.fill: parent
                                        anchors.margins: 5
                                        text: "Contoh: " + modelData.example
                                        color: root.textColor
                                        font.family: "JetBrainsMono Nerd Font"
                                        font.pixelSize: 12
                                        wrapMode: Text.Wrap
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
