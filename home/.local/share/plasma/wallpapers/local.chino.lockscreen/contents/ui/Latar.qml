import QtQuick

// Tidak ada animasi: layar kunci bisa menyala berjam-jam.
Item {
    id: root

    property string picture
    readonly property real unit: height / 1200

    Image {  // diperbesar dan ditempel ke kiri, jadi wajahnya pindah ke kanan jam
        source: root.picture
        width: Math.max(parent.width, parent.height * 1.6) * 1.36
        height: width / 1.6
        fillMode: Image.PreserveAspectCrop
        sourceSize.width: 1920
        asynchronous: true
        opacity: status === Image.Ready ? 1 : 0
    }
    Rectangle { anchors.fill: parent; color: "#141427"; opacity: .3 }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            orientation: Gradient.Horizontal
            GradientStop { position: 0; color: "#f0141427" }
            GradientStop { position: .42; color: "#c81a1a34" }
            GradientStop { position: .62; color: "#701f2145" }
            GradientStop { position: .8; color: "#001f2145" }
        }
    }
    Rectangle {
        anchors.fill: parent
        gradient: Gradient {
            GradientStop { position: .55; color: "#00141427" }
            GradientStop { position: 1; color: "#d02a2450" }
        }
    }

    Repeater {  // bintang
        model: 26
        Rectangle {
            required property int index
            x: root.width * .6 * ((index * .7549) % 1); y: root.height * .8 * ((index * .5698 + .05) % 1)
            width: (2 + index % 3) * root.unit; height: width; radius: width / 2
            color: "#e6e9ff"; opacity: .25 + .12 * (index % 5)
        }
    }
    Repeater {  // kelopak
        model: 12
        Rectangle {
            required property int index
            readonly property real rand: (index * .5698 + .3) % 1
            x: root.width * ((index * .7549 + .1) % 1); y: root.height * ((index * .4142 + .55) % 1)
            width: (12 + 10 * rand) * root.unit; height: width * .62; radius: height / 2; topLeftRadius: 1
            rotation: 360 * rand
            color: index % 3 ? "#f5c2e7" : "#b4befe"; opacity: .25 + .35 * rand
        }
    }

    component Ear: Item {
        width: 60 * root.unit; height: 150 * root.unit; transformOrigin: Item.Bottom
        Rectangle { anchors.fill: parent; radius: width / 2; color: "#f4f3ff" }
        Rectangle { anchors { fill: parent; margins: 16 * root.unit; topMargin: 18 * root.unit } radius: width / 2; color: "#f5a9cb" }
    }
    Item {  // kelinci mengintip dari bawah
        x: 150 * root.unit; anchors.bottom: parent.bottom; opacity: .9
        width: 260 * root.unit; height: 120 * root.unit
        Ear { x: 40 * root.unit; anchors.bottom: parent.bottom; anchors.bottomMargin: 70 * root.unit; rotation: -14 }
        Ear { x: 160 * root.unit; anchors.bottom: parent.bottom; anchors.bottomMargin: 70 * root.unit; rotation: 14 }
        Rectangle { width: parent.width; height: width; radius: width / 2; color: "#f4f3ff" }
        Repeater {
            model: [70, 172]
            Rectangle { required property int modelData; x: modelData * root.unit; y: 62 * root.unit; width: 18 * root.unit; height: 22 * root.unit; radius: width / 2; color: "#1e1e2e" }
        }
        Repeater {
            model: [38, 190]
            Rectangle { required property int modelData; x: modelData * root.unit; y: 90 * root.unit; width: 32 * root.unit; height: 16 * root.unit; radius: height / 2; color: "#f5a9cb"; opacity: .8 }
        }
    }
}
