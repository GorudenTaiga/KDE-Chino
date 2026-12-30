import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import Qt.labs.platform as Platform
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.plasmoid
import org.kde.plasma.plasma5support as P5Support

PlasmoidItem {
    id: root

    property string homeDir: Platform.StandardPaths.writableLocation(Platform.StandardPaths.HomeLocation).toString().replace("file://", "")
    readonly property var avatarChoices: [
        { label: "Chino Classic", path: "file://" + homeDir + "/.config/fastfetch/chino-logo.png" },
        { label: "Chino Maid", path: "file://" + homeDir + "/Pictures/Chino-Sprites/chino_2025_maid.png" },
        { label: "Chino Frame", path: "file://" + homeDir + "/Pictures/Chino-Sprites/chino_2021_avatar.png" },
        { label: "Tippy Conductor", path: "file://" + homeDir + "/Pictures/Chino-Sprites/tippy_2023.png" },
        { label: "Mecha-Tippy", path: "file://" + homeDir + "/Pictures/Chino-Sprites/chino_tippy_2024.png" }
    ]
    readonly property int safeAvatarIdx: ((Number(Plasmoid.configuration.avatarIndex || 0) % avatarChoices.length) + avatarChoices.length) % avatarChoices.length
    readonly property string avatarPath: avatarChoices[safeAvatarIdx].path

    readonly property string activeProvider: Plasmoid.configuration.provider || "ollama"
    readonly property color bgColor: Plasmoid.configuration.bgColor || "#ee1e1e2e"
    readonly property color surfaceColor: Plasmoid.configuration.surfaceColor || "#313244"
    readonly property color inputBgColor: Plasmoid.configuration.inputBgColor || "#313244"
    readonly property color borderColor: Plasmoid.configuration.borderColor || "#7074c7ec"
    readonly property color accentColor: Plasmoid.configuration.accentColor || "#74c7ec"
    readonly property color textColor: Plasmoid.configuration.textColor || "#cdd6f4"
    readonly property color subtextColor: Plasmoid.configuration.subtextColor || "#a6adc8"
    readonly property color userBubbleTextColor: Plasmoid.configuration.userBubbleTextColor || "#11111b"
    property var ollamaModels: ["gemma4:e4b"]
    readonly property string selectedModel: {
        if (activeProvider === "openrouter") return Plasmoid.configuration.openrouterModel
        if (activeProvider === "custom") return Plasmoid.configuration.customModel
        const wanted = Plasmoid.configuration.ollamaModel
        return ollamaModels.indexOf(wanted) < 0 ? ollamaModels[0] : wanted
    }
    readonly property string mode: Plasmoid.configuration.mode || "tools"
    readonly property var modes: [
        { id: "obrolan", label: "Obrolan", hint: "Hanya menjawab, tanpa alat" },
        { id: "tools", label: "Tools", hint: "Bekerja di belakang layar" },
        { id: "kendali", label: "Kendali", hint: "Memakai kursor & keyboard" }
    ]
    property int toolCount: 23
    property int memCount: 0
    property bool bridgeOnline: false
    property bool busy: false
    property string pendingImageB64: ""
    property string pendingImagePath: ""
    property string pendingImageMime: "image/png"
    property string pendingImageLabel: "Gambar terlampir"
    property string statusText: "Siap membantu ☕"
    property string lastUsage: ""  // pemakaian token jawaban terakhir
    property var chatListRef: null
    property bool historyLoaded: false
    property var hafalOffer: null  // pekerjaan terakhir yang bisa dihafalkan
    property string pendingConfirmId: ""
    property string pendingConfirmCommand: ""

    function bridgeRequest(method, path, body, onDone, onProgress) {
        bridge.request(method, path, body, onDone, onProgress)
    }

    Bridge { id: bridge }

    ListModel {
        id: chatModel
    }

    function scrollToBottom() {
        if (root.chatListRef) root.chatListRef.positionViewAtEnd()
    }

    function checkBridgeHealth(loadChats) {
        bridgeRequest("GET", "/health", null, function(xhr) {
            if (xhr.status === 200) {
                try {
                    var data = JSON.parse(xhr.responseText)
                    root.bridgeOnline = !!data.ok
                    if (data.tools && data.tools.length) root.toolCount = data.tools.length
                    root.memCount = Number(data.memories_count || 0)
                    if (data.ollama_models && data.ollama_models.length > 0) {
                        root.ollamaModels = data.ollama_models
                    }
                    if (!root.busy && ollamaStarter.status) {
                        root.statusText = ollamaStarter.status
                    } else if (!root.busy) {
                        root.statusText = root.lastUsage || root.toolCount + " tools · " + root.memCount + " memori ☕"
                    }
                    if (loadChats && !root.historyLoaded) loadHistory()
                } catch (e) {}
            } else {
                root.bridgeOnline = false
                if (!root.busy) root.statusText = "Bridge offline (chino-ai-agent.service)"
            }
        })
    }

    OllamaStarter {
        id: ollamaStarter
        provider: root.activeProvider
        request: root.bridgeRequest
        onFinished: root.checkBridgeHealth(root.expanded)
    }

    function loadHistory() {
        bridgeRequest("GET", "/history", null, function(xhr) {
            root.historyLoaded = true
            chatModel.clear()
            if (xhr.status === 200) {
                try {
                    var data = JSON.parse(xhr.responseText)
                    var list = data.messages || []
                    if (list.length > 0) {
                        for (var i = 0; i < list.length; i++) {
                            chatModel.append({
                                role: list[i].role || "assistant",
                                content: list[i].content || "",
                                toolsUsed: list[i].toolsUsed || ""
                            })
                        }
                        root.scrollToBottom()
                        return
                    }
                } catch (e) {}
            }
            chatModel.append({
                role: "assistant",
                content: "Halo! Aku **Chino AI v2** ☕\nSekarang dilengkapi **23 OS tools**, **memori catatan**, **streaming**, **riwayat persisten**, & **Vision screenshot (📷)**!\n- *\"Ingat bahwa proyek utamaku ada di ~/Projects\"*\n- *\"Di mana folder instalasi dolphin?\"*\n- *\"Klik 📷 lalu tanya error di layar ini\"*",
                toolsUsed: ""
            })
        })
    }

    function clearHistory() {
        bridgeRequest("DELETE", "/history", null, function(xhr) {
            chatModel.clear()
            root.pendingImageB64 = ""
            root.pendingImagePath = ""
            root.lastUsage = ""
            root.hafalOffer = null
            root.statusText = "Riwayat dibersihkan"
        })
    }

    function captureScreenshot(mode) {
        if (root.busy) return
        var shotMode = mode || "fullscreen"
        root.statusText = shotMode === "region" ? "Pilih area layar..." : "Mengambil screenshot..."
        bridgeRequest("POST", "/screenshot", { mode: shotMode }, function(xhr) {
            if (xhr.status === 200) {
                try {
                    var res = JSON.parse(xhr.responseText)
                    root.pendingImageB64 = res.image_b64 || ""
                    root.pendingImageMime = res.mime || "image/png"
                    root.pendingImagePath = "file://" + (res.path || "") + "?t=" + Date.now()
                    root.pendingImageLabel = shotMode === "region" ? "Screenshot area" : "Screenshot layar"
                    root.statusText = "Screenshot siap! Ketik pertanyaanmu 📷"
                } catch (e) {
                    root.statusText = "Gagal membaca screenshot"
                }
            } else {
                root.statusText = "Gagal ambil screenshot"
            }
        })
    }

    function pasteFromClipboard(targetInput, fallbackTextPaste) {
        if (root.busy) return
        bridgeRequest("POST", "/clipboard_image", {}, function(xhr) {
            if (xhr.status === 200) {
                try {
                    var res = JSON.parse(xhr.responseText)
                    if (res.has_image && res.image_b64) {
                        root.pendingImageB64 = res.image_b64
                        root.pendingImageMime = res.mime || "image/png"
                        root.pendingImagePath = "file://" + (res.path || "") + "?t=" + Date.now()
                        root.pendingImageLabel = "Gambar dari clipboard"
                        root.statusText = "Gambar terpasang! Ketik pertanyaan lalu Enter 📷"
                        return
                    }
                    if (res.error) {
                        root.statusText = res.error
                        return
                    }
                } catch (e) {}
            }
            if (fallbackTextPaste && targetInput) {
                targetInput.paste()
            } else {
                root.statusText = "Tidak ada gambar di clipboard"
            }
        })
    }

    function attachImageFile(fileUrl) {
        if (root.busy || !fileUrl) return
        bridgeRequest("POST", "/image_file", { path: String(fileUrl) }, function(xhr) {
            try {
                var res = JSON.parse(xhr.responseText)
                if (res.has_image && res.image_b64) {
                    root.pendingImageB64 = res.image_b64
                    root.pendingImageMime = res.mime || "image/png"
                    root.pendingImagePath = "file://" + (res.path || "") + "?t=" + Date.now()
                    var parts = (res.path || "").split("/")
                    root.pendingImageLabel = parts[parts.length - 1] || "Gambar terlampir"
                    root.statusText = "Gambar terpasang! Ketik pertanyaan lalu Enter 📷"
                } else {
                    root.statusText = res.error || "File bukan gambar"
                }
            } catch (e) {
                root.statusText = "Gagal membaca file gambar"
            }
        })
    }

    function cycleProvider() {
        const order = ["ollama", "openrouter", "custom"]
        Plasmoid.configuration.provider = order[(order.indexOf(root.activeProvider) + 1) % order.length]
        ollamaStarter.start()
        root.statusText = ollamaStarter.status || ("Provider: " + root.activeProvider)
    }

    function sendMessage(text) {
        var imgB64 = root.pendingImageB64
        var imgMime = root.pendingImageMime || "image/png"
        var prompt = (text || "").trim()
        if (!prompt && imgB64) prompt = "Jelaskan gambar ini secara ringkas."
        if (!prompt || root.busy) return
        root.hafalOffer = null
        root.pendingImageB64 = ""
        root.pendingImagePath = ""
        root.pendingImageMime = "image/png"

        chatModel.append({ role: "user", content: (imgB64 ? "📷 " : "") + prompt, toolsUsed: "" })
        var assistantIdx = chatModel.count
        chatModel.append({ role: "assistant", content: "…", toolsUsed: "" })
        root.scrollToBottom()
        root.busy = true
        root.statusText = imgB64 ? "Menganalisis screenshot..." : (root.mode === "obrolan" ? "Menulis balasan..." : "Berpikir / memanggil tool...")

        // Send last 12 turns (excluding the placeholder we just appended)
        var msgs = []
        var end = assistantIdx
        var start = Math.max(0, end - 12)
        for (var i = start; i < end; i++) {
            var item = chatModel.get(i)
            msgs.push({ role: item.role, content: item.content })
        }

        var lastLen = 0
        var buf = ""
        var accText = ""
        var toolsArr = []

        function handleChunk(textAll) {
            if (!textAll || textAll.length <= lastLen) return
            buf += textAll.slice(lastLen)
            lastLen = textAll.length
            var lines = buf.split("\n")
            buf = lines.pop()
            for (var i = 0; i < lines.length; i++) {
                var ln = lines[i].trim()
                if (!ln) continue
                try {
                    var ev = JSON.parse(ln)
                    if (ev.type === "tool") {
                        toolsArr.push(ev.name)
                        chatModel.setProperty(assistantIdx, "toolsUsed", toolsArr.join("  ·  "))
                        root.statusText = "Menjalankan " + ev.name
                    } else if (ev.type === "confirm") {
                        root.pendingConfirmId = ev.id
                        root.pendingConfirmCommand = ev.command
                        root.statusText = "Menunggu persetujuanmu"
                        confirmTimeout.restart()
                    } else if (ev.type === "status") {
                        root.statusText = ev.text
                    } else if (ev.type === "delta") {
                        accText += ev.text
                        chatModel.setProperty(assistantIdx, "content", accText)
                        root.scrollToBottom()
                    } else if (ev.type === "error") {
                        chatModel.setProperty(assistantIdx, "content", "⚠️ " + ev.error)
                        root.statusText = "Error"
                    } else if (ev.type === "done") {
                        if (ev.reply && !accText) {
                            chatModel.setProperty(assistantIdx, "content", ev.reply)
                        }
                        root.hafalOffer = ev.hafal || null
                        root.lastUsage = ev.usage && ev.usage.requests > 0
                            ? ev.usage.requests + " request · " + ((ev.usage.input + ev.usage.output) / 1000).toLocaleString(Qt.locale("id_ID"), "f", 1) + " rb token"
                            : ""
                        root.statusText = root.lastUsage || (toolsArr.length > 0 ? ("Selesai (" + toolsArr.length + " tool) ☕") : "Siap membantu ☕")
                        checkBridgeHealth(true)
                    }
                } catch (e) {}
            }
        }

        var request = {
            provider: root.activeProvider,
            model: root.selectedModel,
            messages: msgs,
            mode: root.mode,
            image_b64: imgB64,
            image_mime: imgMime
        }
        bridgeRequest("POST", "/chat_stream", request, function(xhr) {
            if (xhr.status === 200) handleChunk(xhr.responseText)
            root.busy = false
            root.closeConfirm()
            if (xhr.status !== 200 && !accText) {
                chatModel.setProperty(assistantIdx, "content", "Gagal (" + xhr.status + "): pastikan `chino-ai-agent.service` & Ollama aktif.")
                root.statusText = "Koneksi gagal (" + xhr.status + ")"
            }
            root.scrollToBottom()
        }, function(xhr) {
            handleChunk(xhr.responseText)
        })
    }

    function closeConfirm() {
        confirmTimeout.stop()
        root.pendingConfirmId = ""
        root.pendingConfirmCommand = ""
    }

    function answerConfirm(approve) {
        var answer = { id: root.pendingConfirmId, approve: approve }
        closeConfirm()
        root.statusText = approve ? "Menjalankan perintah..." : "Perintah dibatalkan"
        bridgeRequest("POST", "/confirm", answer, function(xhr) {
            if (xhr.status !== 200) root.statusText = "Konfirmasi sudah tidak berlaku"
        })
    }

    Timer {
        id: confirmTimeout
        interval: 60000
        onTriggered: root.closeConfirm()
    }

    Component.onCompleted: checkBridgeHealth(false)

    onExpandedChanged: {
        if (!root.expanded) return
        ollamaStarter.start()
        checkBridgeHealth(true)
    }

    compactRepresentation: Item {
        Layout.preferredWidth: pillRow.implicitWidth + 14
        Layout.preferredHeight: 28
        Layout.minimumWidth: 32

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

            Item {
                width: 22
                height: 22
                Rectangle { id: avatarMask; anchors.fill: parent; radius: width / 2; visible: false }
                Image {
                    anchors.fill: parent
                    source: root.avatarPath
                    sourceSize.width: 48
                    sourceSize.height: 48
                    fillMode: Image.PreserveAspectCrop
                    layer.enabled: true
                    layer.effect: OpacityMask { maskSource: avatarMask }
                }
                Rectangle {
                    anchors.fill: parent
                    radius: width / 2
                    color: "transparent"
                    border.width: 1
                    visible: root.busy || !root.bridgeOnline  // cincin hanya saat sibuk atau terputus
                    border.color: root.busy ? "#f5c2e7" : "#f38ba8"
                }
            }

            Text {
                text: "AI"
                color: root.textColor
                font.family: "Nunito"
                font.pixelSize: 13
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
        id: panelBg
        Layout.preferredWidth: 430
        Layout.preferredHeight: 580
        Layout.minimumWidth: 360
        Layout.minimumHeight: 420
        radius: 12
        color: Plasmoid.formFactor === PlasmaCore.Types.Planar ? root.bgColor : "transparent"  // di panel, latarnya dari popup Plasma
        border.width: imgDropArea.containsDrag ? 1 : 0
        border.color: "#a6e3a1"

        DropArea {
            id: imgDropArea
            anchors.fill: parent
            keys: ["text/uri-list"]
            onDropped: function(drop) {
                if (drop.hasUrls && drop.urls.length > 0) {
                    root.attachImageFile(drop.urls[0])
                }
            }
        }

        ColumnLayout {
            anchors.fill: parent
            anchors.margins: 12
            spacing: 9

            // Header
            RowLayout {
                Layout.fillWidth: true
                spacing: 7

                Item {
                    width: 34; height: 34
                    Rectangle { id: hdrMask; anchors.fill: parent; radius: width / 2; visible: false }
                    Image {
                        anchors.fill: parent
                        source: root.avatarPath
                        sourceSize.width: 68
                        sourceSize.height: 68
                        fillMode: Image.PreserveAspectCrop
                        asynchronous: true
                        layer.enabled: true
                        layer.effect: OpacityMask { maskSource: hdrMask }
                    }
                    Rectangle {
                        anchors.fill: parent; radius: width / 2; color: "transparent"
                        border.width: 1; border.color: "#74c7ec"
                    }
                    MouseArea {
                        anchors.fill: parent
                        cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            var nxt = (root.safeAvatarIdx + 1) % root.avatarChoices.length
                            Plasmoid.configuration.avatarIndex = nxt
                            root.statusText = "Avatar: " + root.avatarChoices[nxt].label
                        }
                    }
                }

                ColumnLayout {
                    Layout.fillWidth: true
                    spacing: 0
                    Text {
                        text: "Chino AI"
                        color: root.textColor
                        font.family: "Nunito"
                        font.pixelSize: 14
                        font.bold: true
                    }
                    Text {
                        text: root.statusText
                        color: root.subtextColor
                        font.family: "Nunito"
                        font.pixelSize: 12
                        elide: Text.ElideRight
                        Layout.fillWidth: true
                    }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor; border.width: 1; border.color: root.accentColor
                    implicitWidth: provTxt.implicitWidth + 14; implicitHeight: 24
                    Text {
                        id: provTxt; anchors.centerIn: parent
                        text: root.activeProvider === "ollama" ? "Ollama" : (root.activeProvider === "openrouter" ? "OpenRouter" : "Custom")
                        color: root.accentColor; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.cycleProvider() }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor
                    implicitWidth: webTxt.implicitWidth + 12; implicitHeight: 24
                    Text {
                        id: webTxt; anchors.centerIn: parent; text: "WebUI"
                        color: "#b4befe"; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: Qt.openUrlExternally("http://localhost:3000") }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor; border.width: 1; border.color: "#45475a"
                    implicitWidth: clrTxt.implicitWidth + 12; implicitHeight: 24
                    Text {
                        id: clrTxt; anchors.centerIn: parent; text: "Clear"
                        color: "#f38ba8"; font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                    }
                    MouseArea { anchors.fill: parent; cursorShape: Qt.PointingHandCursor; onClicked: root.clearHistory() }
                }

                Rectangle {
                    radius: 8; color: root.surfaceColor
                    implicitWidth: 24; implicitHeight: 24
                    Text {
                        anchors.centerIn: parent; text: "\u{f0493}"
                        color: root.textColor; font.family: "JetBrainsMono Nerd Font"; font.pixelSize: 14
                    }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: Plasmoid.internalAction("configure").trigger()
                    }
                }
            }

            // Model yang dipakai, dan apa yang boleh dilakukan AI
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                Rectangle {
                    Layout.fillWidth: true; height: 24; radius: 6; color: root.surfaceColor
                    Text {
                        anchors.verticalCenter: parent.verticalCenter
                        anchors.left: parent.left; anchors.leftMargin: 8
                        anchors.right: parent.right; anchors.rightMargin: 8
                        text: "Model: " + root.selectedModel
                        color: root.accentColor; font.family: "JetBrainsMono Nerd Font"; font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                }

                Rectangle {
                    implicitHeight: 24; radius: 6; implicitWidth: modeRow.implicitWidth
                    color: root.surfaceColor
                    Row {
                        id: modeRow
                        Repeater {
                            model: root.modes
                            Rectangle {
                                id: modeButton
                                required property var modelData
                                readonly property bool chosen: root.mode === modelData.id
                                // Oranye menandai mode yang menggerakkan mouse.
                                readonly property color tone: modelData.id === "kendali" ? "#fab387" : root.accentColor
                                height: 24; radius: 6; implicitWidth: modeLabel.implicitWidth + 16
                                color: chosen ? tone : "transparent"
                                Text {
                                    id: modeLabel; anchors.centerIn: parent
                                    text: modeButton.modelData.label
                                    color: modeButton.chosen ? "#11111b" : (modeArea.containsMouse ? root.textColor : root.subtextColor)
                                    font.family: "Nunito"; font.pixelSize: 12; font.bold: true
                                }
                                MouseArea {
                                    id: modeArea
                                    anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                                    Accessible.role: Accessible.RadioButton
                                    Accessible.name: modeButton.modelData.label
                                    onClicked: {
                                        Plasmoid.configuration.mode = modeButton.modelData.id
                                        if (!root.busy) root.statusText = modeButton.modelData.hint
                                    }
                                }
                            }
                        }
                    }
                }
            }

            // Chat History
            ListView {
                id: chatList
                Component.onCompleted: root.chatListRef = chatList
                Layout.fillWidth: true
                Layout.fillHeight: true
                clip: true
                spacing: 8
                model: chatModel

                delegate: Column {
                    width: chatList.width
                    spacing: 3

                    Rectangle {
                        visible: model.role === "assistant" && model.toolsUsed !== ""
                        width: Math.min(toolBadgeTxt.implicitWidth + 14, chatList.width * 0.92)
                        height: toolBadgeTxt.implicitHeight + 6
                        radius: 6; color: "#2a45475a"; border.width: 1; border.color: "#5574c7ec"
                        Text {
                            id: toolBadgeTxt; x: 7; y: 3
                            width: Math.min(implicitWidth, chatList.width * 0.92 - 14)
                            text: "󰒓 " + model.toolsUsed
                            color: "#89dceb"; font.family: "JetBrainsMono Nerd Font"; font.pixelSize: 12
                            wrapMode: Text.Wrap
                        }
                    }

                    Item {
                        width: chatList.width
                        height: bubble.height

                        Rectangle {
                            id: bubble
                            readonly property bool isUser: model.role === "user"
                            width: Math.min(msgText.implicitWidth + 20, chatList.width * 0.88)
                            height: msgText.implicitHeight + 14
                            anchors.right: isUser ? parent.right : undefined
                            anchors.left: isUser ? undefined : parent.left
                            radius: 12
                            color: isUser ? root.accentColor : root.surfaceColor
                            border.width: isUser ? 0 : 1
                            border.color: root.borderColor

                            TextEdit {
                                id: msgText
                                x: 10; y: 7
                                width: Math.min(implicitWidth, chatList.width * 0.88 - 20)
                                text: model.content
                                textFormat: bubble.isUser ? TextEdit.PlainText : TextEdit.MarkdownText
                                color: bubble.isUser ? root.userBubbleTextColor : root.textColor
                                font.family: "Nunito"; font.pixelSize: 13
                                wrapMode: TextEdit.Wrap
                                readOnly: true; selectByMouse: true
                                selectedTextColor: root.userBubbleTextColor; selectionColor: "#f5c2e7"
                                onLinkActivated: function(link) { Qt.openUrlExternally(link) }
                            }
                        }
                    }
                }
            }

            // Persetujuan sebelum run_command dijalankan
            Rectangle {
                visible: root.pendingConfirmId !== ""
                Layout.fillWidth: true
                Layout.preferredHeight: confirmCol.implicitHeight + 20
                radius: 12
                color: root.surfaceColor
                border.width: 1
                border.color: "#f9e2af"

                ColumnLayout {
                    id: confirmCol
                    anchors.left: parent.left
                    anchors.right: parent.right
                    anchors.top: parent.top
                    anchors.margins: 10
                    spacing: 8

                    Text {
                        Layout.fillWidth: true
                        text: "Chino ingin menjalankan perintah ini:"
                        textFormat: Text.PlainText
                        color: root.textColor; font.family: "Nunito"; font.pixelSize: 13; font.bold: true
                        wrapMode: Text.Wrap
                    }
                    ScrollView {
                        Layout.fillWidth: true
                        Layout.preferredHeight: Math.min(confirmCmd.implicitHeight, 140)
                        ScrollBar.vertical.policy: confirmCmd.implicitHeight > 140 ? ScrollBar.AlwaysOn : ScrollBar.AsNeeded
                        TextArea {
                            id: confirmCmd
                            text: root.pendingConfirmCommand
                            textFormat: TextEdit.PlainText
                            readOnly: true
                            selectByMouse: true
                            wrapMode: TextEdit.WrapAnywhere
                            color: root.textColor; font.family: "JetBrainsMono Nerd Font"; font.pixelSize: 13
                            background: Rectangle { radius: 8; color: root.inputBgColor; border.width: 1; border.color: root.borderColor }
                        }
                    }
                    RowLayout {
                        Layout.fillWidth: true
                        spacing: 8
                        Item { Layout.fillWidth: true }
                        Repeater {
                            model: [{ label: "Batal", approve: false }, { label: "Jalankan", approve: true }]
                            delegate: Rectangle {
                                implicitWidth: confirmLbl.implicitWidth + 24
                                implicitHeight: 28
                                radius: 8
                                color: modelData.approve ? root.accentColor : "transparent"
                                border.width: 1
                                border.color: modelData.approve ? root.accentColor : root.subtextColor
                                Text {
                                    id: confirmLbl
                                    anchors.centerIn: parent
                                    text: modelData.label
                                    color: modelData.approve ? root.userBubbleTextColor : root.textColor
                                    font.family: "Nunito"; font.pixelSize: 13; font.bold: true
                                }
                                MouseArea {
                                    anchors.fill: parent
                                    cursorShape: Qt.PointingHandCursor
                                    onClicked: root.answerConfirm(modelData.approve)
                                }
                            }
                        }
                    }
                }
            }

            HafalCard {
                id: hafalCard
                Layout.fillWidth: true
                Layout.preferredHeight: implicitHeight
                request: root.bridgeRequest
                textColor: root.textColor; subtextColor: root.subtextColor; accentColor: root.accentColor
                color: root.surfaceColor
                onSaved: name => root.statusText = "Dihafal. Ketik \"" + name + "\" di KRunner"
                onOfferChanged: if (offer !== root.hafalOffer) root.hafalOffer = offer
                Connections {
                    target: root
                    function onHafalOfferChanged() { hafalCard.offer = root.hafalOffer }
                }
            }

            // Pending Screenshot Preview chip
            Rectangle {
                visible: root.pendingImageB64 !== ""
                Layout.fillWidth: true
                Layout.preferredHeight: 46
                height: 46
                radius: 8
                color: "#2a313244"
                border.width: 1
                border.color: "#74c7ec"
                clip: true

                RowLayout {
                    anchors.fill: parent
                    anchors.margins: 6
                    spacing: 8

                    Rectangle {
                        Layout.preferredWidth: 56
                        Layout.preferredHeight: 34
                        Layout.maximumWidth: 56
                        Layout.maximumHeight: 34
                        radius: 6
                        color: "#11111b"
                        clip: true

                        Image {
                            anchors.fill: parent
                            fillMode: Image.PreserveAspectCrop
                            source: root.pendingImagePath
                            sourceSize.width: 112
                            sourceSize.height: 68
                            asynchronous: true
                            cache: false
                        }
                    }
                    Text {
                        Layout.fillWidth: true
                        text: root.pendingImageLabel + " — siap dikirim!"
                        color: "#cdd6f4"; font.family: "Nunito"; font.pixelSize: 12
                        elide: Text.ElideRight
                    }
                    Rectangle {
                        width: 22; height: 22; radius: 6; color: "#45475a"
                        Text { anchors.centerIn: parent; text: "×"; color: "#f38ba8"; font.pixelSize: 14; font.bold: true }
                        MouseArea {
                            anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                            onClicked: { root.pendingImageB64 = ""; root.pendingImagePath = ""; root.pendingImageMime = "image/png" }
                        }
                    }
                }
            }

            // Quick Action Chips
            RowLayout {
                Layout.fillWidth: true
                spacing: 5
                Repeater {
                    model: [
                        Plasmoid.configuration.scrumEnabled
                            ? { label: "Scrum", prompt: "Ringkas Daily Scrum hari ini & yang masih BELUM" }
                            : { label: "Git", prompt: "Cek status git dan diff proyek aktif di ~/Projects" },
                        { label: "Sistem", prompt: "Cek status CPU, RAM, GPU, dan container Docker" },
                        { label: "Clip", prompt: "Baca isi clipboard saat ini lalu bantu ringkas/jelaskan" },
                        { label: "Area 📷", action: "region" }
                    ]
                    delegate: Rectangle {
                        Layout.fillWidth: true
                        height: 22
                        radius: 6
                        color: chipMouse.containsMouse ? "#3374c7ec" : root.surfaceColor
                        border.width: 1
                        border.color: chipMouse.containsMouse ? root.accentColor : "#33585b70"
                        Text {
                            anchors.centerIn: parent
                            text: modelData.label
                            color: root.subtextColor
                            font.family: "Nunito"
                            font.pixelSize: 12
                            font.bold: true
                        }
                        MouseArea {
                            id: chipMouse
                            anchors.fill: parent
                            hoverEnabled: true
                            cursorShape: Qt.PointingHandCursor
                            onClicked: {
                                if (modelData.action === "region") root.captureScreenshot("region")
                                else if (!root.busy) root.sendMessage(modelData.prompt)
                            }
                        }
                    }
                }
            }

            // Input bar
            RowLayout {
                Layout.fillWidth: true
                spacing: 6

                // Screenshot button (#8 Vision - left-click fullscreen, right-click region)
                Rectangle {
                    radius: 8; width: 34; height: 34
                    color: root.pendingImageB64 !== "" ? "#4074c7ec" : root.surfaceColor
                    border.width: 1; border.color: root.pendingImageB64 !== "" ? root.accentColor : "#45475a"
                    Text { anchors.centerIn: parent; text: "📷"; font.pixelSize: 14 }
                    MouseArea {
                        anchors.fill: parent
                        acceptedButtons: Qt.LeftButton | Qt.RightButton
                        cursorShape: Qt.PointingHandCursor
                        onClicked: function(mouse) {
                            root.captureScreenshot(mouse.button === Qt.RightButton ? "region" : "fullscreen")
                        }
                    }
                }

                // Paste image from clipboard button
                Rectangle {
                    radius: 8; width: 34; height: 34
                    color: pasteBtnMouse.containsMouse ? "#4089dceb" : root.surfaceColor
                    border.width: 1; border.color: pasteBtnMouse.containsMouse ? root.accentColor : "#45475a"
                    Text { anchors.centerIn: parent; text: "📋"; font.pixelSize: 14 }
                    MouseArea {
                        id: pasteBtnMouse
                        anchors.fill: parent; hoverEnabled: true; cursorShape: Qt.PointingHandCursor
                        onClicked: root.pasteFromClipboard(promptInput, false)
                    }
                }

                TextField {
                    id: promptInput
                    Layout.fillWidth: true
                    placeholderText: "Tanya / tempel gambar (Ctrl+V)"
                    placeholderTextColor: "#6c7086"
                    color: root.textColor; font.family: "Nunito"; font.pixelSize: 13
                    background: Rectangle {
                        radius: 8; color: root.inputBgColor
                        border.width: 1; border.color: promptInput.activeFocus ? root.accentColor : "#45475a"
                    }
                    Keys.priority: Keys.BeforeItem
                    Keys.onPressed: function(event) {
                        if (event.matches(StandardKey.Paste)) {
                            event.accepted = true
                            root.pasteFromClipboard(promptInput, true)
                        }
                    }
                    onAccepted: {
                        if ((text.trim().length > 0 || root.pendingImageB64 !== "") && !root.busy) {
                            var t = text; text = ""; root.sendMessage(t)
                        }
                    }
                }

                Rectangle {
                    radius: 8; width: 38; height: 34
                    color: root.busy ? "#45475a" : "#74c7ec"
                    Text { anchors.centerIn: parent; text: root.busy ? "…" : "➤"; color: "#11111b"; font.pixelSize: 14; font.bold: true }
                    MouseArea {
                        anchors.fill: parent; cursorShape: Qt.PointingHandCursor
                        onClicked: {
                            if ((promptInput.text.trim().length > 0 || root.pendingImageB64 !== "") && !root.busy) {
                                var t = promptInput.text; promptInput.text = ""; root.sendMessage(t)
                            }
                        }
                    }
                }
            }
        }
    }
}
