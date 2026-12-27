import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    id: page

    property string cfg_provider
    property string cfg_ollamaModel
    property string cfg_openrouterModel
    property string cfg_customModel

    readonly property var providers: ["ollama", "openrouter", "custom"]
    readonly property var addresses: [
        { label: "Google Gemini", url: "https://generativelanguage.googleapis.com/v1beta/openai", keys: "https://aistudio.google.com/apikey" },
        { label: "OpenAI", url: "https://api.openai.com/v1", keys: "https://platform.openai.com/api-keys" },
        { label: "Lainnya", url: "", keys: "" }
    ]
    readonly property bool local: cfg_provider === "ollama"
    readonly property bool custom: cfg_provider === "custom"
    readonly property string model: local ? cfg_ollamaModel : (custom ? cfg_customModel : cfg_openrouterModel)
    readonly property string keyPage: custom ? addresses[addressCombo.currentIndex].keys : "https://openrouter.ai/settings/keys"
    readonly property bool filled: !local && !!state_[cfg_provider] && state_[cfg_provider].filled
    readonly property bool addressChanged: custom && addressField.text.trim() !== (state_.custom ? state_.custom.base_url : "")
    // Dibaca jendela pengaturan: tombol Terapkan ikut menyala saat kunci diisi.
    readonly property bool unsavedChanges: !local && (keyField.text !== "" || (filled && addressChanged))
    property var state_: ({})
    property var models: []
    property string note: ""
    property bool failed: false
    property string browser: "ai"
    property bool browserReady: true
    property int serial: 0
    property bool filling: false

    function say(text, isError) {
        note = text
        failed = !!isError
    }

    function answer(xhr) {
        try { return JSON.parse(xhr.responseText) } catch (e) { return { ok: false, error: "Bridge tidak menjawab. Periksa chino-ai-agent.service" } }
    }

    function setModel(name) {
        if (local) cfg_ollamaModel = name
        else if (custom) cfg_customModel = name
        else cfg_openrouterModel = name
    }

    // Mengganti isi ComboBox juga mengganti tulisannya, jadi model pilihan dipasang kembali.
    function setModels(list) {
        filling = true
        models = list
        modelCombo.currentIndex = list.indexOf(model)
        modelCombo.editText = model
        filling = false
    }

    function showAddress() {
        const url = (state_.custom && state_.custom.base_url) || addresses[0].url
        const known = addresses.findIndex(a => a.url === url)
        addressCombo.currentIndex = known < 0 ? addresses.length - 1 : known
        addressField.text = url
    }

    function loadModels() {
        const mine = ++serial   // jawaban untuk penyedia sebelumnya diabaikan
        setModels([])
        if (!local && !filled) return say("Isi kunci, lalu klik Simpan kunci.")
        say("Memuat daftar model...")
        const done = function(list, error) {
            if (mine !== serial) return
            if (error) return say(error, true)
            setModels(list)
            if (!list.length) return say(local ? "Ollama mati atau belum punya model." : "Tidak ada model yang bisa memakai alat.", true)
            if (list.indexOf(model) < 0) return say("Model \"" + model + "\" tidak ada di daftar. Pilih yang lain.", true)
            say(list.length + " model tersedia.")
        }
        if (local) bridge.request("GET", "/health", null, xhr => { const r = answer(xhr); done(r.ollama_models || [], r.ok ? "" : r.error) })
        else bridge.request("POST", "/models", { provider: cfg_provider }, xhr => { const r = answer(xhr); done(r.models || [], r.ok ? "" : r.error) })
    }

    function refresh() {
        bridge.request("GET", "/provider", null, xhr => {
            const r = answer(xhr)
            if (xhr.status !== 200) return say(r.error, true)
            state_ = r
            showAddress()
            loadModels()
        })
    }

    // Langsung berlaku, sama seperti perintah chino-kontrol browser.
    function chooseBrowser(which) {
        bridge.request("POST", "/kontrol/browser", which ? { browser: which } : {}, xhr => {
            const r = answer(xhr)
            if (!r.ok) return
            browser = r.browser
            browserReady = r.siap
        })
    }

    // Dipanggil tombol Simpan kunci, dan oleh jendela pengaturan saat OK atau Terapkan.
    function saveConfig() {
        if (!unsavedChanges) return
        const body = { provider: cfg_provider }
        if (keyField.text !== "") body.key = keyField.text.trim()
        if (custom) body.base_url = addressField.text.trim()
        bridge.request("POST", "/provider", body, xhr => {
            const r = answer(xhr)
            if (!r.ok) return say(r.error, true)
            keyField.clear()
            state_ = r
            loadModels()
        })
    }

    onCfg_providerChanged: {
        keyField.clear()
        if (state_.custom) { showAddress(); loadModels() }
    }
    Component.onCompleted: { refresh(); chooseBrowser("") }

    // Izinnya dinyalakan di jendela lain, jadi keadaannya ditengok lagi.
    Timer {
        interval: 2000; repeat: true
        running: page.visible && page.browser === "saya" && !page.browserReady
        onTriggered: page.chooseBrowser("")
    }

    Bridge { id: bridge }

    ComboBox {
        Kirigami.FormData.label: "Penyedia:"
        model: ["Ollama (di laptop ini)", "OpenRouter", "Gemini, OpenAI, atau lainnya"]
        currentIndex: Math.max(0, page.providers.indexOf(page.cfg_provider))
        onActivated: page.cfg_provider = page.providers[currentIndex]
    }

    ComboBox {
        id: addressCombo
        visible: page.custom
        Kirigami.FormData.label: "Layanan:"
        model: page.addresses.map(a => a.label)
        onActivated: addressField.text = page.addresses[currentIndex].url
    }

    TextField {
        id: addressField
        visible: page.custom
        Kirigami.FormData.label: "Alamat:"
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        placeholderText: "https://.../v1"
    }

    RowLayout {
        visible: !page.local
        Kirigami.FormData.label: "Kunci API:"
        TextField {
            id: keyField
            Layout.preferredWidth: Kirigami.Units.gridUnit * 13
            echoMode: TextInput.Password
            placeholderText: page.filled ? "Sudah tersimpan" : "Tempel kunci di sini"
            onAccepted: page.saveConfig()
        }
        Button {
            text: "Simpan kunci"
            enabled: page.unsavedChanges
            onClicked: page.saveConfig()
        }
    }

    Button {
        visible: !page.local && page.keyPage !== ""
        flat: true
        icon.name: "internet-web-browser"
        text: "Buka halaman pembuatan kunci"
        onClicked: Qt.openUrlExternally(page.keyPage)
    }

    RowLayout {
        Kirigami.FormData.label: "Model:"
        ComboBox {
            id: modelCombo
            Layout.preferredWidth: Kirigami.Units.gridUnit * 17
            editable: true
            model: page.models
            onEditTextChanged: if (!page.filling && editText.trim() !== "") page.setModel(editText.trim())
            Connections {
                target: page
                function onModelChanged() { if (modelCombo.editText !== page.model) modelCombo.editText = page.model }
            }
            Component.onCompleted: editText = page.model
        }
        Button {
            icon.name: "view-refresh"
            onClicked: page.loadModels()
            ToolTip.text: "Muat ulang daftar model"
            ToolTip.visible: hovered
        }
    }

    Label {
        Layout.maximumWidth: Kirigami.Units.gridUnit * 20
        visible: text !== ""
        text: page.note
        color: page.failed ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
        wrapMode: Text.WordWrap
    }

    Label {
        Layout.maximumWidth: Kirigami.Units.gridUnit * 20
        opacity: 0.72
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
        text: page.local ? "Gratis dan tidak mengirim apa pun ke internet, tetapi memakai banyak RAM."
                         : "Kunci disimpan di ~/.config/ai-agents/providers.env, bukan di pengaturan widget. Percakapan dan isi halaman yang dibaca AI dikirim ke penyedia ini, dan pemakaiannya bisa berbayar."
    }

    Kirigami.Separator { Kirigami.FormData.isSection: true }

    ComboBox {
        Kirigami.FormData.label: "Browser untuk AI:"
        model: ["Jendela terpisah", "Chromium yang sedang kupakai"]
        currentIndex: page.browser === "saya" ? 1 : 0
        onActivated: page.chooseBrowser(currentIndex ? "saya" : "ai")
    }

    RowLayout {
        visible: page.browser === "saya" && !page.browserReady
        Kirigami.FormData.label: "Izinkan sekali:"
        TextField {
            id: inspectField
            Layout.preferredWidth: Kirigami.Units.gridUnit * 16
            readOnly: true
            text: "chrome://inspect/#remote-debugging"
        }
        Button {
            text: "Salin"
            icon.name: "edit-copy"
            onClicked: { inspectField.selectAll(); inspectField.copy() }
        }
    }

    Label {
        Layout.maximumWidth: Kirigami.Units.gridUnit * 20
        opacity: 0.72
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
        text: page.browser !== "saya" ? "AI membuka Chromium sendiri dengan profil kosong. Akun dan tab-mu tidak tersentuh."
            : page.browserReady ? "Siap. Saat AI mulai bekerja, Chromium bertanya \"Allow remote debugging?\"; klik Allow. AI bisa melihat semua tab dan akun yang sedang masuk. Mengirim dan menghapus tetap ditanyakan dulu."
            : "Tempel alamat di atas ke Chromium-mu, lalu centang \"Allow remote debugging for this browser instance\"."
    }
}
