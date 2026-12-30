import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid

PlasmoidItem {
    id: root

    readonly property bool isDesktop: Plasmoid.formFactor === PlasmaCore.Types.Planar
    preferredRepresentation: isDesktop ? fullRepresentation : compactRepresentation
    Plasmoid.backgroundHints: PlasmaCore.Types.NoBackground

    property date nowTime: new Date()
    property date todayDate: new Date()
    property int viewYear: todayDate.getFullYear()
    property int viewMonth: todayDate.getMonth() // 0-indexed

    readonly property bool isCurrentMonth: (viewYear === todayDate.getFullYear() && viewMonth === todayDate.getMonth())
    readonly property var monthNames: [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    readonly property var dayHeaders: ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]

    readonly property color bgColor: plasmoid.configuration.bgColor || "#d91e1e2e"
    readonly property color borderColor: plasmoid.configuration.borderColor || "#6674c7ec"
    readonly property color accentColor: plasmoid.configuration.accentColor || "#74c7ec"
    readonly property color weekendColor: plasmoid.configuration.weekendColor || "#f38ba8"
    readonly property color textColor: plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color dimColor: plasmoid.configuration.dimColor || "#585b70"
    readonly property bool showWeather: plasmoid.configuration.showWeather !== false

    property string weatherTemp: ""
    property string weatherIcon: "☁"
    property string weatherDesc: ""
    property bool weatherBusy: false

    toolTipMainText: Qt.formatDateTime(root.nowTime, "dddd, d MMMM yyyy")
    toolTipSubText: root.weatherTemp ? (root.weatherIcon + " " + root.weatherTemp + (root.weatherDesc ? " · " + root.weatherDesc : "")) : "Kalender Rabbit House"

    function weatherGlyph(desc) {
        var d = (desc || "").toLowerCase()
        if (d.indexOf("thunder") >= 0 || d.indexOf("storm") >= 0) return "⛈"
        if (d.indexOf("rain") >= 0 || d.indexOf("drizzle") >= 0 || d.indexOf("shower") >= 0) return "🌧"
        if (d.indexOf("snow") >= 0) return "❄"
        if (d.indexOf("fog") >= 0 || d.indexOf("mist") >= 0 || d.indexOf("haze") >= 0) return "🌫"
        if (d.indexOf("partly") >= 0 || d.indexOf("cloud") >= 0 || d.indexOf("overcast") >= 0) return "⛅"
        if (d.indexOf("clear") >= 0 || d.indexOf("sun") >= 0) return "☀"
        return "☁"
    }

    function fetchWeather() {
        if (!root.showWeather || root.weatherBusy) return
        root.weatherBusy = true
        var loc = encodeURIComponent((plasmoid.configuration.weatherLocation || "").trim())
        var url = "https://wttr.in/" + loc + "?format=%t|%C"
        var xhr = new XMLHttpRequest()
        xhr.open("GET", url, true)
        xhr.onreadystatechange = function() {
            if (xhr.readyState !== 4) return
            root.weatherBusy = false
            if (xhr.status === 200) {
                var raw = (xhr.responseText || "").trim()
                if (raw && raw.indexOf("|") >= 0 && raw.indexOf("<") < 0) {
                    var parts = raw.split("|")
                    root.weatherTemp = parts[0].replace(/^\+/, "").trim()
                    root.weatherDesc = (parts[1] || "").trim()
                    root.weatherIcon = root.weatherGlyph(root.weatherDesc)
                }
            }
        }
        xhr.send()
    }

    // Refresh panel clock & midnight rollover every 15s (zero per-second wakeups)
    Timer {
        interval: 15000
        running: true
        repeat: true
        onTriggered: {
            var now = new Date()
            root.nowTime = now
            if (now.getDate() !== root.todayDate.getDate()
                    || now.getMonth() !== root.todayDate.getMonth()
                    || now.getFullYear() !== root.todayDate.getFullYear()) {
                var wasCurrent = root.isCurrentMonth
                root.todayDate = now
                if (wasCurrent) {
                    root.viewYear = now.getFullYear()
                    root.viewMonth = now.getMonth()
                }
            }
        }
    }

    // Refresh weather every 30 minutes
    Timer {
        interval: 1800000
        running: root.showWeather
        repeat: true
        onTriggered: root.fetchWeather()
    }

    Component.onCompleted: Qt.callLater(fetchWeather)

    function buildCells(year, month) {
        var first = new Date(year, month, 1)
        var startDow = first.getDay() // 0 = Sun
        var daysInMonth = new Date(year, month + 1, 0).getDate()
        var daysInPrev = new Date(year, month, 0).getDate()
        var cells = []
        for (var i = 0; i < 42; i++) {
            var dayNum = 0
            var inMonth = false
            var isToday = false
            var dow = i % 7
            if (i < startDow) {
                dayNum = daysInPrev - startDow + 1 + i
            } else if (i < startDow + daysInMonth) {
                dayNum = i - startDow + 1
                inMonth = true
                isToday = (year === root.todayDate.getFullYear()
                           && month === root.todayDate.getMonth()
                           && dayNum === root.todayDate.getDate())
            } else {
                dayNum = i - (startDow + daysInMonth) + 1
            }
            cells.push({
                day: dayNum,
                inMonth: inMonth,
                isToday: isToday,
                isWeekend: (dow === 0 || dow === 6)
            })
        }
        return cells
    }

    readonly property var calendarCells: buildCells(viewYear, viewMonth)

    function prevMonth() {
        if (viewMonth === 0) {
            viewMonth = 11
            viewYear -= 1
        } else {
            viewMonth -= 1
        }
    }

    function nextMonth() {
        if (viewMonth === 11) {
            viewMonth = 0
            viewYear += 1
        } else {
            viewMonth += 1
        }
    }

    function goToday() {
        var now = new Date()
        nowTime = now
        todayDate = now
        viewYear = now.getFullYear()
        viewMonth = now.getMonth()
    }

    compactRepresentation: Item {
        Layout.preferredWidth: pillRow.implicitWidth + 16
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
            id: pillRow
            anchors.centerIn: parent
            spacing: 7

            Text {
                text: Qt.formatDateTime(root.nowTime, "ddd, d MMM")
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
                font.bold: true
            }

            Text {
                text: Qt.formatDateTime(root.nowTime, "HH:mm")
                color: root.accentColor
                font.family: "JetBrainsMono Nerd Font"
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

    fullRepresentation: Item {
        id: rootItem
        implicitWidth: 336
        implicitHeight: 296
        Layout.preferredWidth: 336
        Layout.preferredHeight: 296
        Layout.minimumWidth: 320
        Layout.minimumHeight: 280

        DropShadow {
            visible: root.isDesktop
            anchors.fill: card
            horizontalOffset: 0
            verticalOffset: 6
            radius: 12
            samples: 15
            cached: true
            color: "#66000000"
            source: card
        }

        Rectangle {
            id: card
            anchors.fill: parent
            anchors.margins: root.isDesktop ? 4 : 0
            radius: 12
            color: root.isDesktop ? root.bgColor : "transparent"
            border.width: root.isDesktop ? 1 : 0
            border.color: root.borderColor
            antialiasing: true

            // Subtle top highlight hairline for frosted glass feel (desktop only)
            Rectangle {
                visible: root.isDesktop
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: 18
                anchors.rightMargin: 18
                anchors.topMargin: 1
                height: 1
                radius: 1
                color: "#22ffffff"
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: 16
                anchors.rightMargin: 16
                anchors.topMargin: 14
                anchors.bottomMargin: 14
                spacing: 8

                // Header: Month Year + Weather Pill + Navigation
                RowLayout {
                    Layout.fillWidth: true
                    spacing: 6

                    ColumnLayout {
                        spacing: 0
                        Layout.fillWidth: true

                        RowLayout {
                            spacing: 6
                            Text {
                                text: root.monthNames[root.viewMonth]
                                color: root.textColor
                                font.family: "Nunito"
                                font.pixelSize: 18
                                font.bold: true
                            }
                            Text {
                                text: String(root.viewYear)
                                color: root.accentColor
                                font.family: "Nunito"
                                font.pixelSize: 15
                                font.weight: Font.DemiBold
                            }
                        }

                        MouseArea {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 2
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.goToday()
                        }
                    }

                    // Weather pill (click to refresh)
                    Rectangle {
                        visible: root.showWeather && root.weatherTemp !== ""
                        Layout.preferredHeight: 24
                        Layout.preferredWidth: Math.min(96, weatherRow.implicitWidth + 14)
                        radius: 12
                        color: wMouse.containsMouse ? "#33f5c2e7" : "#1df5c2e7"
                        border.width: 1
                        border.color: "#55f5c2e7"

                        RowLayout {
                            id: weatherRow
                            anchors.centerIn: parent
                            spacing: 4
                            Text {
                                text: root.weatherIcon
                                font.pixelSize: 12
                            }
                            Text {
                                text: root.weatherTemp
                                color: root.textColor
                                font.family: "JetBrainsMono Nerd Font"
                                font.pixelSize: 12
                                font.bold: true
                            }
                        }
                        MouseArea {
                            id: wMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.fetchWeather()
                        }
                    }

                    // Today pill (only shown when browsing another month)
                    Rectangle {
                        visible: !root.isCurrentMonth
                        Layout.preferredHeight: 24
                        Layout.preferredWidth: todayTxt.implicitWidth + 16
                        radius: 12
                        color: todayMouse.containsMouse ? "#4474c7ec" : "#2274c7ec"
                        border.width: 1
                        border.color: "#5574c7ec"

                        Text {
                            id: todayTxt
                            anchors.centerIn: parent
                            text: "Today"
                            color: root.accentColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: true
                        }
                        MouseArea {
                            id: todayMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.goToday()
                        }
                    }

                    // Prev button
                    Rectangle {
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        radius: 8
                        color: prevMouse.containsMouse ? "#33cdd6f4" : "#18cdd6f4"
                        Text {
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: -1
                            text: "‹"
                            color: root.textColor
                            font.family: "Nunito"
                            font.pixelSize: 18
                            font.bold: true
                        }
                        MouseArea {
                            id: prevMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.prevMonth()
                        }
                    }

                    // Next button
                    Rectangle {
                        Layout.preferredWidth: 26
                        Layout.preferredHeight: 26
                        radius: 8
                        color: nextMouse.containsMouse ? "#33cdd6f4" : "#18cdd6f4"
                        Text {
                            anchors.centerIn: parent
                            anchors.verticalCenterOffset: -1
                            text: "›"
                            color: root.textColor
                            font.family: "Nunito"
                            font.pixelSize: 18
                            font.bold: true
                        }
                        MouseArea {
                            id: nextMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: root.nextMonth()
                        }
                    }
                }

                // Thin divider
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: "#22b4befe"
                }

                // Weekday headers
                GridLayout {
                    Layout.fillWidth: true
                    columns: 7
                    rowSpacing: 0
                    columnSpacing: 2

                    Repeater {
                        model: root.dayHeaders
                        delegate: Item {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 20
                            Text {
                                anchors.centerIn: parent
                                text: modelData
                                color: (index === 0 || index === 6) ? root.weekendColor : "#9399b2"
                                font.family: "Nunito"
                                font.pixelSize: 12
                                font.bold: true
                            }
                        }
                    }
                }

                // Days grid (6 x 7)
                GridLayout {
                    Layout.fillWidth: true
                    Layout.fillHeight: true
                    columns: 7
                    rowSpacing: 2
                    columnSpacing: 2

                    Repeater {
                        model: root.calendarCells
                        delegate: Item {
                            Layout.fillWidth: true
                            Layout.fillHeight: true

                            Rectangle {
                                anchors.centerIn: parent
                                width: Math.min(parent.width, 34)
                                height: Math.min(parent.height, 28)
                                radius: 8
                                color: {
                                    if (modelData.isToday) return root.accentColor
                                    if (cellMouse.containsMouse && modelData.inMonth) return "#22cdd6f4"
                                    return "transparent"
                                }
                                border.width: modelData.isToday ? 0 : (cellMouse.containsMouse && modelData.inMonth ? 1 : 0)
                                border.color: "#4474c7ec"
                                antialiasing: true

                                Text {
                                    anchors.centerIn: parent
                                    text: String(modelData.day)
                                    font.family: "JetBrainsMono Nerd Font"
                                    font.pixelSize: 13
                                    font.bold: modelData.isToday || modelData.inMonth
                                    color: {
                                        if (modelData.isToday) return "#11111b"
                                        if (!modelData.inMonth) return root.dimColor
                                        if (modelData.isWeekend) return root.weekendColor
                                        return root.textColor
                                    }
                                }
                            }

                            MouseArea {
                                id: cellMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                onDoubleClicked: root.goToday()
                            }
                        }
                    }
                }
            }
        }
    }
}
