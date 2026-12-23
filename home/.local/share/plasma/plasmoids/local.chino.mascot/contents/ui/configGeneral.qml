import QtQuick
import QtQuick.Controls
import QtQuick.Layouts
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    id: page

    property alias cfg_costumeIndex: costumeCombo.currentIndex
    property alias cfg_costumeStyle: styleCombo.currentIndex
    property int cfg_costumeDay
    property alias cfg_companionIndex: companionCombo.currentIndex
    property alias cfg_animateFloat: floatCheck.checked
    property alias cfg_autoQuoteMinutes: quoteSpin.value
    property alias cfg_remindRam: ramCheck.checked
    property alias cfg_remindBackup: backupCheck.checked
    property alias cfg_breakMinutes: breakSpin.value

    ComboBox {
        id: costumeCombo
        Kirigami.FormData.label: "Kostum Chino"
        model: [
            "Witch Chino (2026)",
            "Galaxy Conductor (2023)",
            "Clockwork II (2024)",
            "REGENE Bunny (2020)",
            "Clockwork I (2019)",
            "Diva Idol (2018)",
            "Chronicle Mage (2017)",
            "Magical Chino (2015)"
        ]
        onActivated: page.cfg_costumeDay = clock.dayOf(Date.now() / 1000)  // pilihan ini berlaku mulai hari ini
    }

    Costume { id: clock }

    ComboBox {
        id: styleCombo
        Kirigami.FormData.label: "Ganti kostum"
        model: ["Tetap", "Tiap hari", "Ikut mode kerja"]
    }

    Label {
        Layout.fillWidth: true
        text: ["Selalu memakai kostum di atas.",
               "Kostum di atas dipakai hari ini, besok berganti ke berikutnya.",
               "Fokus, Ngoding, Gaming, dan Hemat punya kostum sendiri. Biasa kembali ke kostum di atas."][styleCombo.currentIndex] ?? ""
        opacity: 0.72
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
    }

    ComboBox {
        id: companionCombo
        Kirigami.FormData.label: "Pendamping Tippy / Kelinci"
        model: [
            "Tippy Conductor (Animasi Kedip)",
            "Tippy Classic",
            "Mecha-Tippy",
            "Black Bunny (Magical 2015)",
            "Angel Bunny (Magical 2015)",
            "Tanpa Pendamping"
        ]
    }

    CheckBox {
        id: floatCheck
        Kirigami.FormData.label: "Animasi"
        text: "Efek mengambang halus & kedipan Tippy"
    }

    SpinBox {
        id: quoteSpin
        Kirigami.FormData.label: "Sapaan Otomatis (menit)"
        from: 0
        to: 120
        stepSize: 5
    }

    Label {
        Layout.fillWidth: true
        text: "Set 0 menit untuk mematikan balon sapaan otomatis (klik Chino kapan saja untuk memunculkan dialog)."
        opacity: 0.72
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
    }

    CheckBox {
        id: ramCheck
        Kirigami.FormData.label: "Kabar"
        text: "RAM hampir penuh"
    }

    CheckBox {
        id: backupCheck
        text: "Backup gagal atau lebih dari 3 hari"
    }

    SpinBox {
        id: breakSpin
        Kirigami.FormData.label: "Ingatkan istirahat setelah (menit)"
        from: 0
        to: 240
        stepSize: 15
    }

    Label {
        Layout.fillWidth: true
        text: "Set 0 menit untuk mematikan. Lima menit tanpa mouse dan keyboard dihitung sebagai istirahat."
        opacity: 0.72
        wrapMode: Text.WordWrap
        font: Kirigami.Theme.smallFont
    }
}
