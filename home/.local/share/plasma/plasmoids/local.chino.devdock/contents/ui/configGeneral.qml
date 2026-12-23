import QtQuick
import QtQuick.Controls
import org.kde.kirigami as Kirigami

Kirigami.FormLayout {
    property alias cfg_showWorkMode: workMode.checked
    property alias cfg_showHealth: health.checked

    CheckBox {
        id: workMode
        Kirigami.FormData.label: "Tampilkan"
        text: "Mode kerja (Fokus, Ngoding, Gaming, Hemat)"
    }

    CheckBox {
        id: health
        text: "Kesehatan sistem"
    }
}
