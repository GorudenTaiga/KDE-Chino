import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import QtMultimedia
import SddmComponents 2.0

Rectangle {
    id: root
    width: 1920
    height: 1080
    color: "#11111b"

    // ------------------------------------------------------------------
    // Palette (Catppuccin Mocha Sapphire, customizable via theme.conf)
    // ------------------------------------------------------------------
    readonly property color colBase: config.BaseColor || "#1e1e2e"
    readonly property color colMantle: config.MantleColor || "#181825"
    readonly property color colSurface: config.SurfaceColor || "#313244"
    readonly property color colText: config.TextColor || "#cdd6f4"
    readonly property color colSubtext: config.SubtextColor || "#bac2de"
    readonly property color colMuted: config.MutedColor || "#7f849c"
    readonly property color colSapphire: config.SapphireColor || "#74c7ec"
    readonly property color colSky: config.SkyColor || "#89dceb"
    readonly property color colLavender: config.LavenderColor || "#b4befe"
    readonly property color colPink: config.PinkColor || "#f5c2e7"
    readonly property color colRed: config.RedColor || "#f38ba8"
    readonly property color colGreen: config.GreenColor || "#a6e3a1"
    readonly property color colYellow: config.YellowColor || "#f9e2af"

    readonly property string fontMain: config.FontFamily || "Nunito"
    readonly property string fontMono: config.MonoFontFamily || "JetBrainsMono Nerd Font"

    // Wallpaper presets (static instant-boot + optional Live MP4)
    readonly property var wallpapers: [
        { name: "Rainy Day",   type: "image", src: "backgrounds/chino-rainy.png" },
        { name: "Chimame-tai", type: "image", src: "backgrounds/chino-night.jpg" },
        { name: "Rabbit House",type: "image", src: "backgrounds/chino-2k.png" },
        { name: "Live Loop",   type: "video", src: "backgrounds/chino-live.mp4" }
    ]
    property int wpIndex: parseInt(config.DefaultBackground || "0") % wallpapers.length
    readonly property var activeWp: wallpapers[wpIndex]
    readonly property bool isVideoActive: activeWp.type === "video"

    // Login state
    property int userIndex: userModel.lastIndex >= 0 ? userModel.lastIndex : 0
    property int sessionIndex: sessionModel.lastIndex >= 0 ? sessionModel.lastIndex : 0
    property bool showPassword: false
    property string errorMessage: ""
    property bool loggingIn: false
    property real shakeOffset: 0

    // Time state
    property date now: new Date()
    readonly property string greetingText: {
        var h = now.getHours()
        if (h < 11) return "Selamat pagi"
        if (h < 15) return "Selamat siang"
        if (h < 19) return "Selamat sore"
        return "Selamat malam"
    }
    readonly property var monthNames: [
        "January", "February", "March", "April", "May", "June",
        "July", "August", "September", "October", "November", "December"
    ]
    readonly property var dayHeaders: ["Su", "Mo", "Tu", "We", "Th", "Fr", "Sa"]

    readonly property real uiScale: Math.max(0.78, Math.min(1.18, root.height / 1080))
    readonly property real panelWidth: Math.round(Math.max(410, Math.min(500, root.width * 0.29)))

    function s(val) {
        return Math.round(val * uiScale)
    }

    function currentUserName() {
        if (userModel.count === 0) return "user"
        var idx = userModel.index(userIndex, 0)
        return userModel.data(idx, Qt.UserRole + 1) || userModel.data(idx, Qt.DisplayRole) || "user"
    }

    function currentUserRealName() {
        if (userModel.count === 0) return ""
        var idx = userModel.index(userIndex, 0)
        return userModel.data(idx, Qt.UserRole + 2) || ""
    }

    function currentSessionName() {
        if (sessionModel.count === 0) return "Plasma (Wayland)"
        var idx = sessionModel.index(sessionIndex, 0)
        return sessionModel.data(idx, Qt.UserRole + 4) || sessionModel.data(idx, Qt.DisplayRole) || "Plasma (Wayland)"
    }

    function buildCalendarCells(d) {
        var y = d.getFullYear()
        var m = d.getMonth()
        var today = d.getDate()
        var startDow = new Date(y, m, 1).getDay()
        var daysInMonth = new Date(y, m + 1, 0).getDate()
        var daysInPrev = new Date(y, m, 0).getDate()
        var cells = []
        for (var i = 0; i < 42; i++) {
            var num = 0
            var inM = false
            var isT = false
            var dow = i % 7
            if (i < startDow) {
                num = daysInPrev - startDow + 1 + i
            } else if (i < startDow + daysInMonth) {
                num = i - startDow + 1
                inM = true
                isT = (num === today)
            } else {
                num = i - (startDow + daysInMonth) + 1
            }
            cells.push({ day: num, inMonth: inM, isToday: isT, isWeekend: (dow === 0 || dow === 6) })
        }
        return cells
    }

    readonly property var calCells: buildCalendarCells(now)

    function doLogin() {
        if (loggingIn) return
        errorMessage = ""
        loggingIn = true
        sddm.login(currentUserName(), passwordField.text, sessionIndex)
    }

    function cycleWallpaper() {
        wpIndex = (wpIndex + 1) % wallpapers.length
    }

    function nextUser() {
        if (userModel.count > 1) {
            userIndex = (userIndex + 1) % userModel.count
        }
    }

    function prevUser() {
        if (userModel.count > 1) {
            userIndex = (userIndex - 1 + userModel.count) % userModel.count
        }
    }

    Timer {
        interval: 1000
        running: true
        repeat: true
        onTriggered: root.now = new Date()
    }

    // SDDM signals
    Connections {
        target: sddm
        function onLoginFailed() {
            root.loggingIn = false
            root.errorMessage = "Password salah, coba lagi ya~"
            passwordField.text = ""
            passwordField.forceActiveFocus()
            shakeAnim.restart()
        }
        function onLoginSucceeded() {
            root.errorMessage = ""
        }
    }

    // Shake animation for wrong password
    SequentialAnimation {
        id: shakeAnim
        NumberAnimation { target: root; property: "shakeOffset"; to: -12; duration: 55; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: 12;  duration: 75; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: -8;  duration: 65; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: 8;   duration: 65; easing.type: Easing.InOutQuad }
        NumberAnimation { target: root; property: "shakeOffset"; to: 0;   duration: 55; easing.type: Easing.InOutQuad }
    }

    // ------------------------------------------------------------------
    // Layer 1: Wallpaper background (Image + optional Live MP4 video)
    // ------------------------------------------------------------------
    Item {
        id: bgLayer
        anchors.fill: parent

        Image {
            id: bgImage
            anchors.fill: parent
            source: root.isVideoActive ? "backgrounds/chino-rainy.png" : root.activeWp.src
            fillMode: Image.PreserveAspectCrop
            smooth: true
            cache: true
            asynchronous: true
        }

        MediaPlayer {
            id: bgPlayer
            source: root.isVideoActive ? Qt.resolvedUrl(root.activeWp.src) : ""
            loops: MediaPlayer.Infinite
            videoOutput: bgVideoOutput
            audioOutput: AudioOutput { muted: true; volume: 0 }
        }

        VideoOutput {
            id: bgVideoOutput
            anchors.fill: parent
            fillMode: VideoOutput.PreserveAspectCrop
            visible: root.isVideoActive
        }

        onVisibleChanged: {
            if (root.isVideoActive) bgPlayer.play()
        }
    }

    Connections {
        target: root
        function onIsVideoActiveChanged() {
            if (root.isVideoActive) {
                bgPlayer.source = Qt.resolvedUrl(root.activeWp.src)
                bgPlayer.play()
            } else {
                bgPlayer.stop()
            }
        }
    }

    // Soft atmospheric vignette so left frosted panel & bottom-right pills pop
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0.0; color: "#7811111b" }
            GradientStop { position: 0.38; color: "#4411111b" }
            GradientStop { position: 0.65; color: "#1411111b" }
            GradientStop { position: 1.0; color: "#2611111b" }
        }
    }

    // Subtle floating rain-bokeh particles on right side
    Item {
        id: particleLayer
        anchors.fill: parent
        visible: (config.EnableParticles !== "false")
        opacity: 0.55

        Repeater {
            model: 18
            delegate: Rectangle {
                id: mote
                readonly property real baseX: ((index * 137) % 100) / 100.0
                readonly property real sz: 6 + (index % 5) * 4
                readonly property int dur: 9000 + (index % 7) * 1800
                width: sz
                height: sz
                radius: sz / 2
                color: (index % 3 === 0) ? "#3389dceb" : ((index % 3 === 1) ? "#28b4befe" : "#22ffffff")
                border.width: 1
                border.color: (index % 3 === 0) ? "#3574c7ec" : "#20ffffff"
                x: Math.round(root.width * (0.36 + baseX * 0.62))
                y: -20

                NumberAnimation on y {
                    from: root.height + 30
                    to: -40
                    duration: mote.dur
                    loops: Animation.Infinite
                    running: true
                }
                SequentialAnimation on opacity {
                    loops: Animation.Infinite
                    running: true
                    NumberAnimation { from: 0.12; to: 0.85; duration: mote.dur * 0.4 }
                    NumberAnimation { from: 0.85; to: 0.12; duration: mote.dur * 0.6 }
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // Layer 2: Asymmetric Left Frosted-Glass Control Center
    // ------------------------------------------------------------------
    Item {
        id: leftGlassContainer
        anchors.left: parent.left
        anchors.top: parent.top
        anchors.bottom: parent.bottom
        anchors.margins: s(26)
        width: root.panelWidth

        DropShadow {
            anchors.fill: leftCard
            horizontalOffset: 0
            verticalOffset: 10
            radius: 26
            samples: 37
            color: "#80000000"
            source: leftCard
        }

        // Real blurred wallpaper backing clipped to rounded card
        ShaderEffectSource {
            id: blurSource
            sourceItem: bgLayer
            sourceRect: Qt.rect(leftGlassContainer.x, leftGlassContainer.y, leftGlassContainer.width, leftGlassContainer.height)
            live: true
            hideSource: false
            visible: false
        }

        Rectangle {
            id: blurMask
            anchors.fill: parent
            radius: s(24)
            visible: false
        }

        FastBlur {
            anchors.fill: parent
            source: blurSource
            radius: 42
            layer.enabled: true
            layer.effect: OpacityMask {
                maskSource: blurMask
            }
        }

        // Tinted Catppuccin Mocha glass overlay
        Rectangle {
            id: leftCard
            anchors.fill: parent
            radius: s(24)
            color: "#bf1e1e2e"
            border.width: 1
            border.color: "#5574c7ec"
            antialiasing: true

            // Top specular highlight hairline
            Rectangle {
                anchors.top: parent.top
                anchors.left: parent.left
                anchors.right: parent.right
                anchors.leftMargin: s(26)
                anchors.rightMargin: s(26)
                anchors.topMargin: 1
                height: 1
                color: "#2effffff"
            }

            ColumnLayout {
                anchors.fill: parent
                anchors.leftMargin: s(28)
                anchors.rightMargin: s(28)
                anchors.topMargin: s(26)
                anchors.bottomMargin: s(22)
                spacing: s(14)

                // ---- 1. Brand / System pill row ----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: s(8)

                    Rectangle {
                        height: s(26)
                        width: brandTxt.implicitWidth + s(20)
                        radius: s(13)
                        color: "#2674c7ec"
                        border.width: 1
                        border.color: "#4474c7ec"
                        Text {
                            id: brandTxt
                            anchors.centerIn: parent
                            text: "☕ " + (config.HeaderTitle || "Rabbit House Café")
                            color: root.colSky
                            font.family: root.fontMain
                            font.pixelSize: s(11)
                            font.bold: true
                        }
                    }

                    Item { Layout.fillWidth: true }

                    // Hostname pill
                    Rectangle {
                        height: s(26)
                        width: hostTxt.implicitWidth + s(18)
                        radius: s(13)
                        color: "#1fffffff"
                        border.width: 1
                        border.color: "#22cdd6f4"
                        Text {
                            id: hostTxt
                            anchors.centerIn: parent
                            text: sddm.hostName || "archlinux"
                            color: root.colSubtext
                            font.family: root.fontMono
                            font.pixelSize: s(10)
                        }
                    }
                }

                // ---- 2. Chrono Widget (Big Clock + Day + Date + Seconds) ----
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: s(2)

                    RowLayout {
                        spacing: s(8)
                        Layout.fillWidth: true

                        Text {
                            text: Qt.formatTime(root.now, config.HourFormat || "HH:mm")
                            color: root.colText
                            font.family: root.fontMono
                            font.pixelSize: s(64)
                            font.bold: true
                        }

                        Rectangle {
                            Layout.alignment: Qt.AlignBottom
                            Layout.bottomMargin: s(12)
                            height: s(24)
                            width: secTxt.implicitWidth + s(14)
                            radius: s(8)
                            color: "#2289dceb"
                            border.width: 1
                            border.color: "#4089dceb"
                            Text {
                                id: secTxt
                                anchors.centerIn: parent
                                text: Qt.formatTime(root.now, "ss")
                                color: root.colSky
                                font.family: root.fontMono
                                font.pixelSize: s(13)
                                font.bold: true
                            }
                        }

                        Item { Layout.fillWidth: true }
                    }

                    Text {
                        text: Qt.formatDate(root.now, "dddd")
                        color: root.colSapphire
                        font.family: root.fontMain
                        font.pixelSize: s(20)
                        font.bold: true
                    }
                    Text {
                        text: Qt.formatDate(root.now, "d MMMM yyyy") + " · " + root.greetingText + "!"
                        color: root.colSubtext
                        font.family: root.fontMain
                        font.pixelSize: s(13)
                    }
                }

                // ---- 3. Mini Calendar Card Widget ----
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: s(206)
                    radius: s(16)
                    color: "#77181825"
                    border.width: 1
                    border.color: "#33b4befe"

                    ColumnLayout {
                        anchors.fill: parent
                        anchors.leftMargin: s(16)
                        anchors.rightMargin: s(16)
                        anchors.topMargin: s(11)
                        anchors.bottomMargin: s(11)
                        spacing: s(5)

                        RowLayout {
                            Layout.fillWidth: true
                            Text {
                                text: root.monthNames[root.now.getMonth()]
                                color: root.colText
                                font.family: root.fontMain
                                font.pixelSize: s(13)
                                font.bold: true
                            }
                            Text {
                                text: String(root.now.getFullYear())
                                color: root.colLavender
                                font.family: root.fontMain
                                font.pixelSize: s(12)
                                font.bold: true
                            }
                            Item { Layout.fillWidth: true }
                            Text {
                                text: "Hari ke-" + Math.ceil((root.now - new Date(root.now.getFullYear(), 0, 0)) / 86400000)
                                color: root.colMuted
                                font.family: root.fontMain
                                font.pixelSize: s(10)
                            }
                        }

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: 1
                            color: "#22b4befe"
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            columns: 7
                            rowSpacing: 0
                            columnSpacing: 2

                            Repeater {
                                model: root.dayHeaders
                                delegate: Item {
                                    Layout.fillWidth: true
                                    Layout.preferredHeight: s(16)
                                    Text {
                                        anchors.centerIn: parent
                                        text: modelData
                                        color: (index === 0 || index === 6) ? root.colRed : root.colMuted
                                        font.family: root.fontMain
                                        font.pixelSize: s(10)
                                        font.bold: true
                                    }
                                }
                            }
                        }

                        GridLayout {
                            Layout.fillWidth: true
                            Layout.fillHeight: true
                            columns: 7
                            rowSpacing: 1
                            columnSpacing: 2

                            Repeater {
                                model: root.calCells
                                delegate: Item {
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true

                                    Rectangle {
                                        anchors.centerIn: parent
                                        width: s(26)
                                        height: s(20)
                                        radius: s(6)
                                        color: modelData.isToday ? root.colSapphire : "transparent"
                                        Text {
                                            anchors.centerIn: parent
                                            text: String(modelData.day)
                                            font.family: root.fontMono
                                            font.pixelSize: s(10)
                                            font.bold: modelData.isToday || modelData.inMonth
                                            color: modelData.isToday
                                                   ? "#11111b"
                                                   : (!modelData.inMonth ? "#45475a" : (modelData.isWeekend ? root.colRed : root.colText))
                                        }
                                    }
                                }
                            }
                        }
                    }
                }

                Item { Layout.fillHeight: true }

                // ---- 4. Login Section (Avatar + User + Password + Submit) ----
                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: s(12)
                    transform: Translate { x: root.shakeOffset }

                    // Avatar + username row
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: s(14)

                        // Circular Kafuu Chino Avatar with Sapphire ring
                        Item {
                            Layout.preferredWidth: s(68)
                            Layout.preferredHeight: s(68)

                            Rectangle {
                                anchors.fill: parent
                                radius: width / 2
                                color: "transparent"
                                border.width: 2.5
                                border.color: passwordField.activeFocus ? root.colSky : root.colSapphire
                            }

                            Rectangle {
                                id: avatarMask
                                anchors.fill: parent
                                anchors.margins: s(4)
                                radius: width / 2
                                visible: false
                            }

                            Image {
                                anchors.fill: parent
                                anchors.margins: s(4)
                                source: config.AvatarFile || "assets/chino-avatar.png"
                                fillMode: Image.PreserveAspectCrop
                                smooth: true
                                layer.enabled: true
                                layer.effect: OpacityMask {
                                    maskSource: avatarMask
                                }
                            }
                        }

                        ColumnLayout {
                            Layout.fillWidth: true
                            spacing: s(2)

                            RowLayout {
                                spacing: s(6)
                                Text {
                                    text: root.currentUserRealName() || root.currentUserName()
                                    color: root.colText
                                    font.family: root.fontMain
                                    font.pixelSize: s(20)
                                    font.bold: true
                                    elide: Text.ElideRight
                                    Layout.fillWidth: true
                                }

                                // User switcher arrows (visible only when >1 user exists)
                                Rectangle {
                                    visible: userModel.count > 1
                                    width: s(22); height: s(22); radius: s(7)
                                    color: prevUMouse.containsMouse ? "#33cdd6f4" : "#18cdd6f4"
                                    Text { anchors.centerIn: parent; text: "‹"; color: root.colText; font.pixelSize: s(14) }
                                    MouseArea { id: prevUMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.prevUser() }
                                }
                                Rectangle {
                                    visible: userModel.count > 1
                                    width: s(22); height: s(22); radius: s(7)
                                    color: nextUMouse.containsMouse ? "#33cdd6f4" : "#18cdd6f4"
                                    Text { anchors.centerIn: parent; text: "›"; color: root.colText; font.pixelSize: s(14) }
                                    MouseArea { id: nextUMouse; anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor; onClicked: root.nextUser() }
                                }
                            }

                            Text {
                                text: "@" + root.currentUserName() + " · " + (config.Subtitle || "Arch Linux")
                                color: root.colMuted
                                font.family: root.fontMain
                                font.pixelSize: s(11)
                            }
                        }
                    }

                    // Password input pill + Login arrow button
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: s(10)

                        Rectangle {
                            Layout.fillWidth: true
                            Layout.preferredHeight: s(46)
                            radius: s(14)
                            color: "#a8181825"
                            border.width: passwordField.activeFocus ? 1.5 : 1
                            border.color: root.errorMessage.length > 0
                                          ? root.colRed
                                          : (passwordField.activeFocus ? root.colSapphire : "#38b4befe")

                            RowLayout {
                                anchors.fill: parent
                                anchors.leftMargin: s(14)
                                anchors.rightMargin: s(10)
                                spacing: s(6)

                                TextField {
                                    id: passwordField
                                    Layout.fillWidth: true
                                    Layout.fillHeight: true
                                    placeholderText: "Masukkan password..."
                                    placeholderTextColor: root.colMuted
                                    color: root.colText
                                    selectionColor: "#5574c7ec"
                                    selectedTextColor: "#eff1f5"
                                    echoMode: root.showPassword ? TextInput.Normal : TextInput.Password
                                    font.family: root.fontMain
                                    font.pixelSize: s(14)
                                    verticalAlignment: TextInput.AlignVCenter
                                    background: Item {}
                                    focus: true

                                    Keys.onReturnPressed: root.doLogin()
                                    Keys.onEnterPressed: root.doLogin()
                                }

                                // Show/hide password toggle
                                Rectangle {
                                    width: s(28)
                                    height: s(28)
                                    radius: s(8)
                                    color: eyeMouse.containsMouse ? "#28cdd6f4" : "transparent"
                                    Text {
                                        anchors.centerIn: parent
                                        text: root.showPassword ? "🙈" : "👁"
                                        font.pixelSize: s(13)
                                        opacity: eyeMouse.containsMouse ? 1.0 : 0.72
                                    }
                                    MouseArea {
                                        id: eyeMouse
                                        anchors.fill: parent
                                        hoverEnabled: true
                                        cursorShape: Qt.PointingHandCursor
                                        onClicked: root.showPassword = !root.showPassword
                                    }
                                }
                            }
                        }

                        // Submit arrow button
                        Rectangle {
                            Layout.preferredWidth: s(48)
                            Layout.preferredHeight: s(46)
                            radius: s(14)
                            color: loginMouse.containsMouse ? root.colSky : root.colSapphire
                            opacity: root.loggingIn ? 0.65 : 1.0

                            Text {
                                anchors.centerIn: parent
                                text: root.loggingIn ? "…" : "→"
                                color: "#11111b"
                                font.family: root.fontMain
                                font.pixelSize: s(20)
                                font.bold: true
                            }

                            MouseArea {
                                id: loginMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: root.doLogin()
                            }
                        }
                    }

                    // Status badges row (CapsLock warning / Error message / Keyboard layout)
                    RowLayout {
                        Layout.fillWidth: true
                        Layout.preferredHeight: s(22)
                        spacing: s(8)

                        Text {
                            visible: root.errorMessage.length > 0
                            text: "⚠ " + root.errorMessage
                            color: root.colRed
                            font.family: root.fontMain
                            font.pixelSize: s(11)
                            font.bold: true
                        }

                        Rectangle {
                            visible: keyboard.capsLock && root.errorMessage.length === 0
                            height: s(20)
                            width: capsTxt.implicitWidth + s(14)
                            radius: s(10)
                            color: "#33f9e2af"
                            border.width: 1
                            border.color: "#66f9e2af"
                            Text {
                                id: capsTxt
                                anchors.centerIn: parent
                                text: "⇪ CAPS LOCK AKTIF"
                                color: root.colYellow
                                font.family: root.fontMain
                                font.pixelSize: s(10)
                                font.bold: true
                            }
                        }

                        Item { Layout.fillWidth: true }

                        // Keyboard layout indicator pill
                        Rectangle {
                            visible: keyboard.layouts && keyboard.layouts.length > 0
                            height: s(20)
                            width: kbTxt.implicitWidth + s(14)
                            radius: s(10)
                            color: kbMouse.containsMouse ? "#30cdd6f4" : "#18cdd6f4"
                            Text {
                                id: kbTxt
                                anchors.centerIn: parent
                                text: "⌨ " + (keyboard.layouts && keyboard.currentLayout < keyboard.layouts.length ? keyboard.layouts[keyboard.currentLayout].shortName.toUpperCase() : "US")
                                color: root.colSubtext
                                font.family: root.fontMono
                                font.pixelSize: s(10)
                            }
                            MouseArea {
                                id: kbMouse
                                anchors.fill: parent
                                hoverEnabled: true
                                cursorShape: Qt.PointingHandCursor
                                onClicked: {
                                    if (keyboard.layouts.length > 1) {
                                        keyboard.currentLayout = (keyboard.currentLayout + 1) % keyboard.layouts.length
                                    }
                                }
                            }
                        }
                    }
                }

                // Divider
                Rectangle {
                    Layout.fillWidth: true
                    Layout.preferredHeight: 1
                    color: "#22b4befe"
                }

                // ---- 5. Bottom Control Bar (Session Picker + Power Buttons) ----
                RowLayout {
                    Layout.fillWidth: true
                    spacing: s(8)

                    // Session dropdown button
                    Rectangle {
                        id: sessionPill
                        Layout.fillWidth: true
                        Layout.preferredHeight: s(34)
                        radius: s(11)
                        color: sesMouse.containsMouse ? "#28cdd6f4" : "#1a181825"
                        border.width: 1
                        border.color: "#33b4befe"

                        RowLayout {
                            anchors.fill: parent
                            anchors.leftMargin: s(12)
                            anchors.rightMargin: s(10)
                            Text {
                                text: "✦ " + root.currentSessionName()
                                color: root.colSubtext
                                font.family: root.fontMain
                                font.pixelSize: s(11)
                                font.bold: true
                                elide: Text.ElideRight
                                Layout.fillWidth: true
                            }
                            Text {
                                text: "▾"
                                color: root.colMuted
                                font.pixelSize: s(11)
                            }
                        }

                        MouseArea {
                            id: sesMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (sessionModel.count > 1) {
                                    root.sessionIndex = (root.sessionIndex + 1) % sessionModel.count
                                }
                            }
                        }
                    }

                    // Sleep
                    Rectangle {
                        Layout.preferredWidth: s(34)
                        Layout.preferredHeight: s(34)
                        radius: s(11)
                        color: slpMouse.containsMouse ? "#33f9e2af" : "#1a181825"
                        border.width: 1
                        border.color: slpMouse.containsMouse ? root.colYellow : "#28b4befe"
                        Text {
                            anchors.centerIn: parent
                            text: "⏾"
                            color: slpMouse.containsMouse ? root.colYellow : root.colSubtext
                            font.pixelSize: s(14)
                        }
                        MouseArea {
                            id: slpMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: sddm.suspend()
                        }
                    }

                    // Reboot
                    Rectangle {
                        Layout.preferredWidth: s(34)
                        Layout.preferredHeight: s(34)
                        radius: s(11)
                        color: rbtMouse.containsMouse ? "#3374c7ec" : "#1a181825"
                        border.width: 1
                        border.color: rbtMouse.containsMouse ? root.colSapphire : "#28b4befe"
                        Text {
                            anchors.centerIn: parent
                            text: "↻"
                            color: rbtMouse.containsMouse ? root.colSapphire : root.colSubtext
                            font.pixelSize: s(16)
                            font.bold: true
                        }
                        MouseArea {
                            id: rbtMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: sddm.reboot()
                        }
                    }

                    // Shutdown
                    Rectangle {
                        Layout.preferredWidth: s(34)
                        Layout.preferredHeight: s(34)
                        radius: s(11)
                        color: pwrMouse.containsMouse ? "#38f38ba8" : "#1a181825"
                        border.width: 1
                        border.color: pwrMouse.containsMouse ? root.colRed : "#28b4befe"
                        Text {
                            anchors.centerIn: parent
                            text: "⏻"
                            color: pwrMouse.containsMouse ? root.colRed : root.colSubtext
                            font.pixelSize: s(14)
                        }
                        MouseArea {
                            id: pwrMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: sddm.powerOff()
                        }
                    }
                }
            }
        }
    }

    // ------------------------------------------------------------------
    // Layer 3: Subtle floating widgets on Right Side (keeps Chino clear!)
    // ------------------------------------------------------------------
    // Top-right mini status badge
    Rectangle {
        anchors.top: parent.top
        anchors.right: parent.right
        anchors.margins: s(26)
        height: s(34)
        width: quoteTxt.implicitWidth + s(28)
        radius: s(17)
        color: "#a81e1e2e"
        border.width: 1
        border.color: "#44b4befe"

        Text {
            id: quoteTxt
            anchors.centerIn: parent
            text: "✨ ご注文はうさぎですか？ · Kafuu Chino"
            color: root.colSubtext
            font.family: root.fontMain
            font.pixelSize: s(11)
            font.bold: true
        }
    }

    // Bottom-right Wallpaper Switcher pill (cycles 3 HD arts + Live MP4 loop!)
    Rectangle {
        anchors.bottom: parent.bottom
        anchors.right: parent.right
        anchors.margins: s(26)
        height: s(36)
        width: wpTxt.implicitWidth + s(28)
        radius: s(18)
        color: wpMouse.containsMouse ? "#cc313244" : "#a81e1e2e"
        border.width: 1
        border.color: root.isVideoActive ? root.colPink : (wpMouse.containsMouse ? root.colSapphire : "#4474c7ec")

        Text {
            id: wpTxt
            anchors.centerIn: parent
            text: (root.isVideoActive ? "🎬 " : "🖼 ") + root.activeWp.name + "  ▸"
            color: root.isVideoActive ? root.colPink : root.colText
            font.family: root.fontMain
            font.pixelSize: s(12)
            font.bold: true
        }

        MouseArea {
            id: wpMouse
            anchors.fill: parent
            hoverEnabled: true
            cursorShape: Qt.PointingHandCursor
            onClicked: root.cycleWallpaper()
        }
    }

    Component.onCompleted: {
        passwordField.forceActiveFocus()
        if (root.isVideoActive) {
            bgPlayer.play()
        }
    }
}
