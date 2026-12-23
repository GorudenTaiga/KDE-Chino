import QtQuick
import QtQuick.Layouts
import Qt5Compat.GraphicalEffects
import org.kde.kirigami 2 as Kirigami

Rectangle {
    id: root
    color: "#11111b"

    property int stage

    onStageChanged: {
        if (stage === 2) {
            introAnim.running = true
        } else if (stage >= 5) {
            fadeOutSpinner.running = true
        }
    }

    // Subtle ambient gradient glow matching Chino SDDM
    Rectangle {
        anchors.centerIn: parent
        width: 520
        height: 520
        radius: 260
        gradient: Gradient {
            GradientStop { position: 0.0; color: "#2874c7ec" }
            GradientStop { position: 0.55; color: "#12b4befe" }
            GradientStop { position: 1.0; color: "transparent" }
        }
    }

    ColumnLayout {
        id: content
        anchors.centerIn: parent
        spacing: 16
        opacity: 0

        Item {
            Layout.alignment: Qt.AlignHCenter
            width: 136
            height: 136

            // Soft Sapphire ring halo
            Rectangle {
                anchors.centerIn: parent
                width: 136
                height: 136
                radius: 68
                color: "transparent"
                border.width: 2.5
                border.color: "#74c7ec"
            }

            Rectangle {
                id: avatarMask
                anchors.centerIn: parent
                width: 122
                height: 122
                radius: 61
                visible: false
            }

            Image {
                anchors.centerIn: parent
                width: 122
                height: 122
                source: "images/chino-avatar.png"
                fillMode: Image.PreserveAspectCrop
                smooth: true
                layer.enabled: true
                layer.effect: OpacityMask {
                    maskSource: avatarMask
                }
            }
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Rabbit House Café"
            color: "#cdd6f4"
            font.family: "Nunito"
            font.pixelSize: 22
            font.bold: true
        }

        Text {
            Layout.alignment: Qt.AlignHCenter
            text: "Arch Linux · KDE Plasma 6"
            color: "#74c7ec"
            font.family: "JetBrainsMono Nerd Font"
            font.pixelSize: 11
        }

        Image {
            id: spinner
            Layout.alignment: Qt.AlignHCenter
            Layout.topMargin: 8
            source: "images/busywidget.svg"
            sourceSize.width: 34
            sourceSize.height: 34
            RotationAnimator on rotation {
                from: 0
                to: 360
                duration: 1800
                loops: Animation.Infinite
                running: true
            }
        }
    }

    OpacityAnimator {
        id: introAnim
        target: content
        from: 0
        to: 1
        duration: 450
        easing.type: Easing.OutCubic
    }

    OpacityAnimator {
        id: fadeOutSpinner
        target: spinner
        from: 1
        to: 0.25
        duration: 300
    }
}
